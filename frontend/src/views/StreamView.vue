<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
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

function onFileSelected(event) {
  if (filePreview.value) URL.revokeObjectURL(filePreview.value)
  selectedFile.value = event.target.files?.[0] || null
  filePreview.value = selectedFile.value ? URL.createObjectURL(selectedFile.value) : ''
  errorMessage.value = ''
}

async function refreshStatus() {
  try {
    sourceStatus.value = await getSourceStatus()
    statusError.value = ''
  } catch (error) {
    statusError.value = error.message
  }
}

async function startAnalysis() {
  if (isWorking.value) return
  isWorking.value = true
  errorMessage.value = ''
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
  <section>
    <div class="page-heading">
      <div>
        <div class="eyebrow">Monitoreo</div>
        <h1>Transmisión de video</h1>
      </div>
      <span class="status-pill" :class="{ danger: sourceStatus.status !== 'connected' || sourceStatus.inference_error || sourceStatus.incident_error || streamError || statusError }">
        {{ sourceStatus.status === 'connected' && !sourceStatus.inference_error && !sourceStatus.incident_error && !streamError && !statusError ? (sourceStatus.inference_ready ? 'Monitoreo activo' : 'Inicializando análisis') : 'Sin monitoreo disponible' }}
      </span>
    </div>

    <div class="source-tabs">
      <button type="button" class="source-tab" :class="{ active: sourceType === 'file' }" @click="sourceType = 'file'">Subir video</button>
      <button type="button" class="source-tab" :class="{ active: sourceType === 'usb' }" @click="sourceType = 'usb'">Cámara USB</button>
      <button type="button" class="source-tab" :class="{ active: sourceType === 'rtsp' }" @click="sourceType = 'rtsp'">Cámara RTSP</button>
    </div>

    <div class="upload-panel">
      <template v-if="sourceType === 'file'">
        <label for="video-file">Archivo MP4</label>
        <input id="video-file" type="file" accept="video/mp4" @change="onFileSelected" />
        <p v-if="selectedFile" class="selected-file-title">{{ selectedFile.name }}</p>
        <div v-if="isWorking && selectedFile" class="upload-progress">
          <div class="upload-progress-bar" :style="{ width: uploadProgress + '%' }"></div>
          <span>{{ uploadProgress }}%</span>
        </div>
        <template v-if="filePreview">
          <p class="muted">Reproducción local independiente del análisis del servidor.</p>
          <video :src="filePreview" controls class="file-preview"></video>
        </template>
      </template>
      <template v-else-if="sourceType === 'usb'">
        <label for="device-index">Índice de cámara USB en el equipo del servidor</label>
        <input id="device-index" v-model.number="deviceIndex" type="number" min="0" step="1" />
      </template>
      <template v-else>
        <label for="rtsp-url">Dirección RTSP sin credenciales</label>
        <input id="rtsp-url" v-model="rtspUrl" type="text" placeholder="rtsp://cámara/ruta" autocomplete="off" />
      </template>
      <div class="upload-actions">
        <button type="button" class="primary-button" :disabled="isWorking || (sourceType === 'file' && !selectedFile) || (sourceType === 'rtsp' && !rtspUrl.trim())" @click="startAnalysis">Iniciar análisis</button>
        <button type="button" class="ghost-button" :disabled="isWorking" @click="stopAnalysis">Detener</button>
      </div>
      <p v-if="errorMessage || statusError || sourceStatus.error_message || sourceStatus.inference_error || sourceStatus.incident_error" class="upload-error" role="alert">
        {{ errorMessage || statusError || sourceStatus.error_message || sourceStatus.inference_error || sourceStatus.incident_error }}
      </p>
    </div>

    <div class="stream-frame">
      <img :src="'/api/stream'" alt="Análisis de la fuente de video activa" @load="streamError = false" @error="streamError = true" />
      <div class="stream-meta">
        Captura: {{ sourceStatus.capture_fps ?? 0 }} FPS · Vista previa: {{ sourceStatus.preview_fps ?? 0 }} FPS · Inferencia: {{ sourceStatus.inference_fps ?? 0 }} FPS
        <span v-if="sourceStatus.frame_delay_seconds != null"> · Retraso: {{ sourceStatus.frame_delay_seconds }} s</span>
        <span v-if="sourceStatus.video_position_seconds != null"> · Posición del video: {{ sourceStatus.video_position_seconds }} s</span>
      </div>
    </div>
  </section>
</template>
