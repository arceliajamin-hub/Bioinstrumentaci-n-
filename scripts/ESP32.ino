#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <math.h>
#include <SPI.h>
#include <TFT_eSPI.h>

TFT_eSPI tft = TFT_eSPI();

#define RAW_PIN 34  

const int FS = 1000;
const uint32_t TS_US = 1000;
const int FFT_N = 1024;

// Ventana de 200 ms (a 1000 Hz) para suavizar las caídas entre disparos musculares
#define BUFFER_ENV_N 200 

#define FONDO TFT_BLACK

// Variables de calibración
float vBaseReposo  = 0.0f;
float vPicoMVC     = 2.0f;
float umbralON     = 0.6f;
float umbralOFF    = 0.3f;

// ==========================================
// FILTROS DIGITALES
// ==========================================
float b0, b1, b2, a1, a2;
float nx1 = 0, nx2 = 0, ny1 = 0, ny2 = 0;
float dcX1 = 0, dcY1 = 0;
const float DC_ALPHA = 0.95f;

void configurarFiltros() {
  float w0 = 2.0f * PI * 60.0f / FS;
  float alpha = sinf(w0) / (2.0f * 10.0f);
  float a0 = 1.0f + alpha;
  b0 = 1.0f / a0;
  b1 = -2.0f * cosf(w0) / a0;
  b2 = b0;
  a1 = b1;
  a2 = (1.0f - alpha) / a0;
  nx1 = nx2 = ny1 = ny2 = 0;
  dcX1 = dcY1 = 0;
}

float filtrarRaw(float x) {
  float yN = b0 * x + b1 * nx1 + b2 * nx2 - a1 * ny1 - a2 * ny2;
  nx2 = nx1; nx1 = x;
  ny2 = ny1; ny1 = yN;

  float yDC = yN - dcX1 + DC_ALPHA * dcY1;
  dcX1 = yN;
  dcY1 = yDC;

  return yDC;
}

// ==========================================
// ENVOLVENTE DIGITAL (RECTIFICACIÓN + INTEGRACIÓN)
// ==========================================
float bufferEnv[BUFFER_ENV_N] = {0};
float sumaEnv = 0.0f;
int idxEnv = 0;
int countEnv = 0;
float envDigital = 0.0f;

void actualizarEnvolventeDigital(float senalFiltrada) {
  float rectificada = fabsf(senalFiltrada);

  if (countEnv < BUFFER_ENV_N) {
    countEnv++;
  } else {
    sumaEnv -= bufferEnv[idxEnv];
  }
  bufferEnv[idxEnv] = rectificada;
  sumaEnv += rectificada;
  idxEnv = (idxEnv + 1) % BUFFER_ENV_N;
  envDigital = sumaEnv / countEnv;
}

// ==========================================
// DETECCIÓN CON HISTÉRESIS ASIMÉTRICA
// ==========================================
bool musculoActivo = false;
uint32_t reps = 0;
uint32_t tCambioON = 0;
uint32_t tCambioOFF = 0;

// Disparo rápido al iniciar el esfuerzo, persistencia para aguantar la fatiga/valle
const uint32_t DEBOUNCE_ON_MS  = 40;  
const uint32_t DEBOUNCE_OFF_MS = 220; 

void actualizarDeteccion(uint32_t ahora) {
  float neto = envDigital - vBaseReposo;
  if (neto < 0.0f) neto = 0.0f;

  if (!musculoActivo) {
    tCambioOFF = 0;
    if (neto >= umbralON) {
      if (tCambioON == 0) tCambioON = ahora;
      if (ahora - tCambioON >= DEBOUNCE_ON_MS) {
        musculoActivo = true;
        reps++;
        tCambioON = 0;
      }
    } else {
      tCambioON = 0;
    }
  } else {
    tCambioON = 0;
    // Para marcar reposo debe mantenerse debajo de umbralOFF de forma ininterrumpida
    if (neto <= umbralOFF) {
      if (tCambioOFF == 0) tCambioOFF = ahora;
      if (ahora - tCambioOFF >= DEBOUNCE_OFF_MS) {
        musculoActivo = false;
        tCambioOFF = 0;
      }
    } else {
      tCambioOFF = 0;
    }
  }
}

// ==========================================
// FREERTOS: TAREA FFT
// ==========================================
float fftBuffers[2][FFT_N];
float fftR[FFT_N];
float fftI[FFT_N];
int pingPong = 0;
int idxFFT = 0;
volatile bool fftOcupada = false;
volatile float mnf = 0.0f;
volatile float mdf = 0.0f;
TaskHandle_t hTareaFFT = NULL;

void ejecutarFFT(float* re, float* im) {
  int j = 0;
  for (int i = 1; i < FFT_N; i++) {
    int bit = FFT_N >> 1;
    while (j & bit) { j ^= bit; bit >>= 1; }
    j ^= bit;
    if (i < j) { float t = re[i]; re[i] = re[j]; re[j] = t; }
  }
  for (int len = 2; len <= FFT_N; len <<= 1) {
    float ang = -2.0f * PI / len;
    float wlenR = cosf(ang), wlenI = sinf(ang);
    for (int i = 0; i < FFT_N; i += len) {
      float wr = 1.0f, wi = 0.0f;
      for (int k = 0; k < len / 2; k++) {
        int u = i + k, v = u + len / 2;
        float vr = re[v] * wr - im[v] * wi;
        float vi = re[v] * wi + im[v] * wr;
        re[v] = re[u] - vr;
        im[v] = im[u] - vi;
        re[u] += vr;
        im[u] += vi;
        float sr = wr * wlenR - wi * wlenI;
        wi = wr * wlenI + wi * wlenR;
        wr = sr;
      }
    }
  }
}

void tareaEspectral(void* pv) {
  int canalListo = 0;
  for (;;) {
    ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
    for (int i = 0; i < FFT_N; i++) {
      fftR[i] = fftBuffers[canalListo][i];
      fftI[i] = 0.0f;
    }
    canalListo = 1 - canalListo; // Corrección de sintaxis

    for (int i = 0; i < FFT_N; i++) {
      float w = 0.5f - 0.5f * cosf(2.0f * PI * i / (FFT_N - 1));
      fftR[i] *= w;
    }

    ejecutarFFT(fftR, fftI);

    float potTotal = 0.0f, sumFP = 0.0f;
    for (int k = 1; k <= FFT_N / 2; k++) {
      float freq = (float)k * FS / FFT_N;
      if (freq < 20.0f || freq > 450.0f) continue;
      float p = fftR[k] * fftR[k] + fftI[k] * fftI[k];
      potTotal += p;
      sumFP += freq * p;
    }

    if (potTotal > 1e-6f) {
      mnf = sumFP / potTotal;
      float acum = 0.0f;
      for (int k = 1; k <= FFT_N / 2; k++) {
        float freq = (float)k * FS / FFT_N;
        if (freq < 20.0f || freq > 450.0f) continue;
        acum += (fftR[k] * fftR[k] + fftI[k] * fftI[k]);
        if (acum >= potTotal / 2.0f) {
          mdf = freq;
          break;
        }
      }
    }
    fftOcupada = false;
  }
}

// ==========================================
// CALIBRACIÓN
// ==========================================
void calibrarSistema() {
  char str[35];
  float offsetRaw = 800.0f;

  tft.fillScreen(FONDO);
  tft.setTextDatum(TL_DATUM);
  tft.setTextColor(TFT_CYAN, FONDO);
  tft.setTextSize(3);
  tft.drawString("CALIBRACION", 20, 20);
  tft.setTextColor(TFT_WHITE, FONDO);
  tft.setTextSize(2);
  tft.drawString("FASE 1: REPOSO", 20, 70);
  tft.drawString("Relaja completamente...", 20, 100);

  for (int i = 3; i > 0; i--) {
    tft.setTextSize(6);
    tft.setTextColor(TFT_YELLOW, FONDO);
    sprintf(str, "%d ", i);
    tft.drawString(str, 200, 180);
    delay(1000);
  }

  tft.fillRect(20, 150, 440, 100, FONDO);
  tft.setTextSize(2);
  tft.setTextColor(TFT_WHITE, FONDO);
  tft.drawString("Midiendo piso base...", 20, 160);

  float sumReposo = 0.0f;
  int cuentaReposo = 0;
  uint32_t tIni = millis();
  while (millis() - tIni < 3000) {
    float rawEMG = analogReadMilliVolts(RAW_PIN);
    offsetRaw += 0.0005f * (rawEMG - offsetRaw);
    float filtrada = filtrarRaw(rawEMG - offsetRaw);
    actualizarEnvolventeDigital(filtrada);

    if (millis() - tIni > 1000) {
      sumReposo += envDigital;
      cuentaReposo++;
    }
    int bar = (int)(400.0f * (millis() - tIni) / 3000.0f);
    tft.fillRect(20, 200, bar, 20, TFT_CYAN);
    delay(1);
  }
  vBaseReposo = (cuentaReposo > 0) ? (sumReposo / cuentaReposo) : 5.0f;

  tft.fillScreen(FONDO);
  tft.setTextColor(TFT_GREEN, FONDO);
  tft.setTextSize(3);
  tft.drawString("CALIBRACION", 20, 20);
  tft.setTextColor(TFT_WHITE, FONDO);
  tft.setTextSize(2);
  tft.drawString("FASE 2: CONTRACCION", 20, 70);
  tft.drawString("Aprieta el musculo...", 20, 100);

  for (int i = 3; i > 0; i--) {
    tft.setTextSize(6);
    tft.setTextColor(TFT_YELLOW, FONDO);
    sprintf(str, "%d ", i);
    tft.drawString(str, 200, 180);
    delay(1000);
  }

  tft.fillRect(20, 150, 440, 100, FONDO);
  tft.setTextSize(3);
  tft.setTextColor(TFT_RED, FONDO);
  tft.drawString("CONTRACCION!", 20, 150);

  float maxMVC = 0.0f;
  tIni = millis();
  while (millis() - tIni < 3000) {
    float rawEMG = analogReadMilliVolts(RAW_PIN);
    offsetRaw += 0.0005f * (rawEMG - offsetRaw);
    float filtrada = filtrarRaw(rawEMG - offsetRaw);
    actualizarEnvolventeDigital(filtrada);

    if (envDigital > maxMVC) maxMVC = envDigital;
    int bar = (int)(400.0f * (millis() - tIni) / 3000.0f);
    tft.fillRect(20, 200, bar, 20, TFT_GREEN);
    delay(1);
  }
  vPicoMVC = maxMVC;

  float delta = vPicoMVC - vBaseReposo;
  if (delta < 1.0f) delta = 1.2f;

  // Umbral ON en 35% del pico; OFF más abajo (18%) para evitar falsos cortes por fatiga
  umbralON  = delta * 0.35f; 
  umbralOFF = delta * 0.18f; 

  if (umbralON < 0.5f) umbralON = 0.5f;
  if (umbralOFF < 0.2f) umbralOFF = 0.2f;

  tft.fillScreen(FONDO);
  tft.setTextSize(3);
  tft.setTextColor(TFT_GREEN, FONDO);
  tft.drawString("CALIBRADO", 20, 20);

  tft.setTextSize(2);
  tft.setTextColor(TFT_WHITE, FONDO);
  sprintf(str, "Reposo Base:  %5.2f mV", vBaseReposo);
  tft.drawString(str, 20, 80);
  sprintf(str, "Disparo ON:  +%5.2f mV", umbralON);
  tft.drawString(str, 20, 120);
  sprintf(str, "Retorno OFF: +%5.2f mV", umbralOFF);
  tft.drawString(str, 20, 160);

  tft.setTextColor(TFT_CYAN, FONDO);
  tft.drawString("Iniciando monitor...", 20, 220);
  delay(2000);
}

void dibujarLayout() {
  tft.fillScreen(FONDO);
  tft.setTextDatum(TL_DATUM);
  tft.setTextColor(TFT_WHITE, FONDO);
  tft.setTextSize(3);
  tft.drawString("MONITOR sEMG", 20, 15);

  tft.setTextSize(2);
  tft.drawString("EMG Neto:", 20, 65);
  tft.drawString("Reps:",     20, 105);
  tft.drawString("Estado:",   20, 145);
  tft.drawString("MNF/MDF:",  20, 185);

  char str[40];
  tft.setTextColor(TFT_DARKGREY, FONDO);
  sprintf(str, "Umbral ON: +%.2f mV", umbralON);
  tft.drawString(str, 20, 280);
}

void setup() {
  Serial.begin(115200);
  delay(500);

  tft.init();
  tft.setRotation(1);
  tft.fillScreen(FONDO);

  analogReadResolution(12);
  analogSetPinAttenuation(RAW_PIN, ADC_11db);

  configurarFiltros();
  calibrarSistema();
  dibujarLayout();

  xTaskCreatePinnedToCore(tareaEspectral, "FFT_Task", 8192, NULL, 1, &hTareaFFT, 0);
  Serial.println("--- MONITOR INICIADO ---");
}

void loop() {
  static uint32_t proximoMuestreo = micros();
  static uint32_t ultimaUI = millis();
  static float offsetRaw = 800.0f;
  static float emgVisualSuave = 0.0f;

  uint32_t ahoraUS = micros();

  // Muestreo determinista a 1000 Hz
  if ((int32_t)(ahoraUS - proximoMuestreo) >= 0) {
    proximoMuestreo += TS_US;

    float rawEMG = analogReadMilliVolts(RAW_PIN);
    offsetRaw += 0.0005f * (rawEMG - offsetRaw);
    float emgFiltrada = filtrarRaw(rawEMG - offsetRaw);

    actualizarEnvolventeDigital(emgFiltrada);
    actualizarDeteccion(millis());

    fftBuffers[pingPong][idxFFT] = emgFiltrada;
    idxFFT++;

    if (idxFFT >= FFT_N) {
      idxFFT = 0;
      if (!fftOcupada && hTareaFFT != NULL) {
        fftOcupada = true;
        pingPong = 1 - pingPong; // Corrección de sintaxis
        xTaskNotifyGive(hTareaFFT);
      }
    }

    if ((int32_t)(micros() - proximoMuestreo) > 4000) {
      proximoMuestreo = micros() + TS_US;
    }
  }

  // Refresco de UI cada 80 ms
  if (millis() - ultimaUI >= 80) {
    ultimaUI = millis();

    float emgNeto = envDigital - vBaseReposo;
    if (emgNeto < 0.0f) emgNeto = 0.0f;

    // Filtro visual exponencial adicional (IIR) para que los números en pantalla no parpadeen
    emgVisualSuave += 0.25f * (emgNeto - emgVisualSuave);

    Serial.printf("%.2f,%.2f,%lu,%s\n",
      envDigital, emgNeto, (unsigned long)reps,
      musculoActivo ? "ACTIVO" : "REPOSO"
    );

    char str[30];
    tft.setTextDatum(TL_DATUM);
    tft.setTextSize(2);

    tft.setTextColor(TFT_YELLOW, FONDO);
    sprintf(str, "%5.2f mV   ", emgVisualSuave);
    tft.drawString(str, 160, 65);

    tft.setTextColor(TFT_WHITE, FONDO);
    sprintf(str, "%5lu     ", (unsigned long)reps);
    tft.drawString(str, 160, 105);

    if (musculoActivo) {
      tft.setTextColor(TFT_GREEN, FONDO);
      tft.drawString("CONTRACCION", 160, 145);
    } else {
      tft.setTextColor(TFT_RED, FONDO);
      tft.drawString("REPOSO     ", 160, 145);
    }

    tft.setTextColor(TFT_CYAN, FONDO);
    sprintf(str, "%.1f / %.1f Hz  ", (float)mnf, (float)mdf);
    tft.drawString(str, 160, 185);

    // Barra de nivel con borrado diferencial corregido
    int wBar = constrain((int)(400.0f * (emgVisualSuave / 2.5f)), 0, 400);
    tft.fillRect(20, 225, wBar, 25, musculoActivo ? TFT_GREEN : TFT_CYAN);
    tft.fillRect(20 + wBar, 225, 400 - wBar, 25, TFT_DARKGREY); // Corrección sintaxis
  }
}
