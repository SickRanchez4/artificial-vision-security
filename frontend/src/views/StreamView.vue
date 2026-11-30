<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { createLiveSource, deleteVideoSource, getSourceStatus, uploadVideoFile } from '../services/api.js'

const sourceType = ref('file')
const selectedFile = ref(null)
const filePreview = ref('')
const uploadProgress = ref(0)
const isWorking = ref(false)
const errorMessage = ref('')
const statusError = ref('')
const deviceIndex = ref(0)
const rtspUrl = ref('')
const sourceStatus = ref({ status: 'idle' })
const streamError = ref(false)
let statusTimer
let statusRequestInProgress = false

const statusLabel = computed(() => {
  if (statusError.value || streamError.value || sourceStatus.value.status === 'error') {
    return 'Fuente con error'
  }
  if (sourceStatus.value.inference_error || sourceStatus.value.incident_error) {
    return 'Análisis con error'
  }
  if (sourceStatus.value.status === 'connected') {
    return sourceStatus.value.inference_ready ? 'Monitoreo activo' : 'Preparando análisis'
  }
  return 'Sin fuente activa'
})

const statusTone = computed(() => {
  if (statusError.value || streamError.value || sourceStatus.value.status === 'error'
    || sourceStatus.value.inference_error || sourceStatus.value.incident_error) {
    return 'danger'
  }
  if (sourceStatus.value.status === 'connected') {
    return sourceStatus.value.inference_ready ? 'success' : 'warning'
  }
  return 'neutral'
})

const statusDescription = computed(() => {
  if (statusError.value) return statusError.value
  if (sourceStatus.value.inference_error) return sourceStatus.value.inference_error
  if (sourceStatus.value.incident_error) return sourceStatus.value.incident_error
  if (streamError.value) return 'No se pudo recibir la vista previa de video.'
  if (sourceStatus.value.error_message) return sourceStatus.value.error_message
  if (sourceStatus.value.status === 'connected' && !sourceStatus.value.inference_ready) {
    return 'La fuente está conectada. El análisis está iniciando.'
  }
  if (sourceStatus.value.status === 'connected') {
    return 'La fuente está conectada y el análisis está procesando video.'
  }
  return 'Selecciona una fuente para comenzar el análisis.'
})

function onFileSelected(event) {
  if (filePreview.value) URL.revokeObjectURL(filePreview.value)
  selectedFile.value = event.target.files?.[0] || null
  filePreview.value = selectedFile.value ? URL.createObjectURL(selectedFile.value) : ''
  errorMessage.value = ''
}

async function refreshStatus() {
  if (statusRequestInProgress) return
  statusRequestInProgress = true
  try {
    sourceStatus.value = await getSourceStatus()
    statusError.value = ''
  } catch (error) {
    statusError.value = error.message
  } finally {
    statusRequestInProgress = false
  }
}

async function startAnalysis() {
  if (isWorking.value) return
  isWorking.value = true
  errorMessage.value = ''
  streamError.value = false
  try {
    if (sourceType.value === 'file') {
      if (!selectedFile.value) return
      uploadProgress.value = 0
      await uploadVideoFile(selectedFile.value, (percent) => { uploadProgress.value = percent })
    } else if (sourceType.value === 'usb') {
      if (!Number.isInteger(deviceIndex.value) || deviceIndex.value < 0) {
        throw new Error('Indica un índice de cámara válido.')
      }
      await createLiveSource({ type: 'usb', device_index: deviceIndex.value })
    } else {
      await createLiveSource({ type: 'rtsp', url: rtspUrl.value.trim() })
    }
    await refreshStatus()
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    isWorking.value = false
  }
}

async function stopAnalysis() {
  if (isWorking.value) return
  isWorking.value = true
  errorMessage.value = ''
  try {
    await deleteVideoSource()
    await refreshStatus()
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    isWorking.value = false
  }
}

onMounted(() => {
  refreshStatus()
  statusTimer = window.setInterval(refreshStatus, 1000)
})
onBeforeUnmount(() => {
  window.clearInterval(statusTimer)
  if (filePreview.value) URL.revokeObjectURL(filePreview.value)
})
</script>

<template>
  <section class="screen-view stream-view">
    <header class="page-heading stream-heading">
      <div class="heading-copy">
        <div class="eyebrow"><span class="eyebrow-line"></span> Centro de operaciones</div>
        <h1>Monitoreo</h1>
        <p class="page-subtitle">Administra la fuente y consulta el estado real del análisis.</p>
      </div>
      <div class="status-card" :data-tone="statusTone" role="status" aria-live="polite">
        <span class="status-indicator" aria-hidden="true"></span>
        <div>
          <strong>{{ statusLabel }}</strong>
          <span>{{ statusDescription }}</span>
        </div>
      </div>
    </header>

    <div class="stream-layout">
      <section class="monitor-card" aria-label="Vista de monitoreo">
        <div class="monitor-card-header">
          <div>
            <span class="section-kicker">Vista de monitoreo</span>
            <strong>Fuente de video</strong>
          </div>
          <span class="live-label" :data-state="statusTone">
            <span></span>{{ sourceStatus.status === 'connected' ? 'Conectada' : 'En espera' }}
          </span>
        </div>

        <div class="stream-screen">
          <img
            v-if="sourceStatus.status === 'connected' && !streamError"
            :src="'/api/stream'"
            alt="Vista de la fuente de video activa con las detecciones del análisis."
            @load="streamError = false"
            @error="streamError = true"
          />
          <div v-else class="stream-placeholder" :data-tone="statusTone">
            <div class="signal-art" aria-hidden="true">
              <span></span><span></span><span></span>
              <svg viewBox="0 0 24 24">
                <rect x="3" y="5" width="13" height="14" rx="2"></rect>
                <path d="m16 10 5-3v10l-5-3"></path>
              </svg>
            </div>
            <strong>{{ streamError ? 'Vista previa no disponible' : 'Sin fuente de video activa' }}</strong>
            <span>{{ streamError ? 'Revisa la conexión o vuelve a iniciar la fuente.' : 'Selecciona un archivo o una cámara para comenzar.' }}</span>
          </div>
          <div v-if="sourceStatus.status === 'connected' && !streamError" class="stream-overlay-label">
            <span class="overlay-dot"></span> VISTA ACTIVA
          </div>
        </div>

        <div class="stream-metrics" aria-label="Métricas de procesamiento">
          <div class="metric-item">
            <span>Captura</span>
            <strong>{{ sourceStatus.capture_fps ?? 0 }} <small>FPS</small></strong>
          </div>
          <div class="metric-item">
            <span>Vista previa</span>
            <strong>{{ sourceStatus.preview_fps ?? 0 }} <small>FPS</small></strong>
          </div>
          <div class="metric-item">
            <span>Inferencia</span>
            <strong>{{ sourceStatus.inference_fps ?? 0 }} <small>FPS</small></strong>
          </div>
          <div v-if="sourceStatus.frame_delay_seconds != null" class="metric-item">
            <span>Retraso</span>
            <strong>{{ sourceStatus.frame_delay_seconds }} <small>s</small></strong>
          </div>
          <div v-if="sourceStatus.video_position_seconds != null" class="metric-item">
            <span>Posición</span>
            <strong>{{ sourceStatus.video_position_seconds }} <small>s</small></strong>
          </div>
        </div>
      </section>

      <aside class="source-console">
        <div class="console-heading">
          <div>
            <span class="section-kicker">Configuración</span>
            <h2>Fuente de análisis</h2>
          </div>
          <span class="single-source-tag">Una activa</span>
        </div>

        <div class="source-tabs" role="group" aria-label="Tipo de fuente de video">
          <button
            type="button"
            class="source-tab"
            :class="{ active: sourceType === 'file' }"
            :aria-pressed="sourceType === 'file'"
            @click="sourceType = 'file'"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M5 3h9l5 5v13H5z"></path><path d="M14 3v6h6M8 14h8M8 17h8"></path>
            </svg>
            <span>MP4</span>
          </button>
          <button
            type="button"
            class="source-tab"
            :class="{ active: sourceType === 'usb' }"
            :aria-pressed="sourceType === 'usb'"
            @click="sourceType = 'usb'"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <rect x="3" y="6" width="18" height="13" rx="3"></rect>
              <circle cx="12" cy="12.5" r="3"></circle><path d="M8 6V4h8v2"></path>
            </svg>
            <span>USB</span>
          </button>
          <button
            type="button"
            class="source-tab"
            :class="{ active: sourceType === 'rtsp' }"
            :aria-pressed="sourceType === 'rtsp'"
            @click="sourceType = 'rtsp'"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 10V7l13-4v18L4 17v-3"></path><path d="M7 17l2 5h4l-2-3"></path>
              <path d="M20 9a4 4 0 0 1 0 6"></path>
            </svg>
            <span>RTSP</span>
          </button>
        </div>

        <div class="source-form">
          <template v-if="sourceType === 'file'">
            <div class="field-heading">
              <label for="video-file">Archivo de video</label>
              <span class="field-hint">MP4 · máx. 256 MiB</span>
            </div>
            <input id="video-file" class="file-input" type="file" accept="video/mp4" @change="onFileSelected" />
            <p v-if="selectedFile" class="selected-file-title">{{ selectedFile.name }}</p>
            <div
              v-if="isWorking && selectedFile"
              class="upload-progress"
              role="progressbar"
              :aria-valuenow="uploadProgress"
              aria-valuemin="0"
              aria-valuemax="100"
              :aria-label="`Progreso de carga: ${uploadProgress}%`"
            >
              <div class="upload-progress-bar" :style="{ width: uploadProgress + '%' }"></div>
              <span>{{ uploadProgress }}%</span>
            </div>
            <template v-if="filePreview">
              <p class="field-helper">Vista local independiente del análisis del servidor.</p>
              <video :src="filePreview" controls class="file-preview"></video>
            </template>
          </template>
          <template v-else-if="sourceType === 'usb'">
            <label for="device-index">Índice de cámara</label>
            <input id="device-index" v-model.number="deviceIndex" type="number" min="0" step="1" />
            <p class="field-helper">La cámara USB debe estar conectada al equipo que ejecuta el backend.</p>
          </template>
          <template v-else>
            <label for="rtsp-url">Dirección de la cámara</label>
            <input
              id="rtsp-url"
              v-model="rtspUrl"
              type="text"
              placeholder="rtsp://cámara/ruta"
              autocomplete="off"
              spellcheck="false"
            />
            <p class="field-helper">Usa una dirección RTSP accesible desde el servidor, sin credenciales.</p>
          </template>

          <div class="source-actions">
            <button
              type="button"
              class="primary-button"
              :disabled="isWorking || (sourceType === 'file' && !selectedFile) || (sourceType === 'rtsp' && !rtspUrl.trim())"
              @click="startAnalysis"
            >
              <span v-if="isWorking" class="button-spinner" aria-hidden="true"></span>
              {{ isWorking ? 'Procesando…' : 'Iniciar análisis' }}
            </button>
            <button
              type="button"
              class="secondary-button"
              :disabled="isWorking || sourceStatus.status !== 'connected'"
              @click="stopAnalysis"
            >
              Detener
            </button>
          </div>

          <div v-if="errorMessage || statusError || sourceStatus.error_message || sourceStatus.inference_error || sourceStatus.incident_error"
            class="feedback-banner feedback-error" role="alert">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="12" cy="12" r="9"></circle><path d="M12 8v5M12 16.5h.01"></path>
            </svg>
            <span>{{ errorMessage || statusError || sourceStatus.error_message || sourceStatus.inference_error || sourceStatus.incident_error }}</span>
          </div>
        </div>
      </aside>
    </div>
  </section>
</template>
