<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

import { deleteEvents, getEvent, getEvents } from '../services/api.js'

const events = ref([])
const selectedEvent = ref(null)
const errorMessage = ref('')
const historyLoading = ref(true)
const refreshing = ref(false)
const selectedLoading = ref(false)
const deleting = ref(false)
const confirmDelete = ref(false)
let hasLoaded = false
let refreshTimer
let requestGeneration = 0

function formatDate(value) {
  return new Intl.DateTimeFormat('es', { dateStyle: 'medium', timeStyle: 'medium' }).format(new Date(value))
}

function statusTone(status) {
  if (status === 'done') return 'success'
  if (status === 'failed') return 'danger'
  return 'warning'
}

async function loadEvents() {
  if (deleting.value) return
  const generation = requestGeneration
  if (hasLoaded) refreshing.value = true
  else historyLoading.value = true
  try {
    const updatedEvents = await getEvents()
    if (generation !== requestGeneration) return
    events.value = updatedEvents
    errorMessage.value = ''
    const nextSelection = updatedEvents.find((event) => event.id === selectedEvent.value?.id)
      || updatedEvents[0]
    if (nextSelection) {
      selectedLoading.value = true
      selectedEvent.value = await getEvent(nextSelection.id)
    } else {
      selectedEvent.value = null
    }
  } catch (error) {
    if (generation === requestGeneration) errorMessage.value = error.message
  } finally {
    if (generation === requestGeneration) {
      hasLoaded = true
      historyLoading.value = false
      refreshing.value = false
      selectedLoading.value = false
    }
  }
}

async function selectEvent(event) {
  if (deleting.value || selectedEvent.value?.id === event.id) return
  const generation = requestGeneration
  selectedLoading.value = true
  errorMessage.value = ''
  try {
    const detail = await getEvent(event.id)
    if (generation === requestGeneration) selectedEvent.value = detail
  } catch (error) {
    if (generation === requestGeneration) errorMessage.value = error.message
  } finally {
    if (generation === requestGeneration) selectedLoading.value = false
  }
}

function requestDelete() {
  confirmDelete.value = true
}

async function deleteReports() {
  if (deleting.value || !events.value.length) return

  confirmDelete.value = false
  deleting.value = true
  requestGeneration += 1
  errorMessage.value = ''
  try {
    await deleteEvents()
    events.value = []
    selectedEvent.value = null
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    deleting.value = false
  }
}

onMounted(() => {
  loadEvents()
  refreshTimer = window.setInterval(loadEvents, 5000)
})
onBeforeUnmount(() => window.clearInterval(refreshTimer))
</script>

<template>
  <section class="screen-view reports-view">
    <header class="page-heading">
      <div class="heading-copy">
        <div class="eyebrow"><span class="eyebrow-line"></span> Registro de eventos</div>
        <h1>Reportes</h1>
        <p class="page-subtitle">Revisa las incidencias registradas y su análisis.</p>
      </div>
      <div class="heading-actions">
        <span class="summary-chip"><strong>{{ events.length }}</strong> {{ events.length === 1 ? 'registro' : 'registros' }}</span>
        <button class="secondary-button" type="button" :disabled="deleting || refreshing" @click="loadEvents">
          <span v-if="refreshing" class="button-spinner" aria-hidden="true"></span>
          {{ refreshing ? 'Actualizando…' : 'Actualizar' }}
        </button>
        <button class="danger-button" type="button" :disabled="deleting || !events.length" @click="requestDelete">
          Borrar todo
        </button>
      </div>
    </header>

    <div v-if="confirmDelete" class="confirmation-banner" role="alert">
      <div>
        <strong>¿Borrar todos los reportes?</strong>
        <span>Se eliminarán también las capturas guardadas. Esta acción no se puede deshacer.</span>
      </div>
      <div class="confirmation-actions">
        <button class="secondary-button" type="button" :disabled="deleting" @click="confirmDelete = false">Conservar</button>
        <button class="danger-button" type="button" :disabled="deleting" @click="deleteReports">
          {{ deleting ? 'Borrando…' : 'Confirmar borrado' }}
        </button>
      </div>
    </div>

    <div v-if="errorMessage" class="feedback-banner feedback-error" role="alert">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="12" cy="12" r="9"></circle><path d="M12 8v5M12 16.5h.01"></path>
      </svg>
      <span>{{ errorMessage }}</span>
      <button class="text-button" type="button" @click="loadEvents">Reintentar</button>
    </div>

    <div v-if="historyLoading" class="reports-loading" role="status" aria-label="Cargando reportes">
      <div class="report-list-skeleton">
        <div v-for="item in 3" :key="item" class="skeleton-row">
          <span class="skeleton-block"></span>
          <span class="skeleton-lines"><i></i><i></i><i></i></span>
        </div>
      </div>
      <div class="report-detail-skeleton"><span></span><i></i><i></i></div>
    </div>

    <div v-else-if="events.length" class="reports-layout">
      <aside class="reports-sidebar">
        <div class="reports-list-heading">
          <div>
            <span class="section-kicker">Historial</span>
            <strong>Incidencias</strong>
          </div>
          <span class="count-badge">{{ events.length }}</span>
        </div>
        <div class="report-list" aria-label="Lista de reportes">
        <button
          v-for="event in events"
          :key="event.id"
          class="report-item"
          :class="{ selected: selectedEvent?.id === event.id }"
          type="button"
          :aria-pressed="selectedEvent?.id === event.id"
          :disabled="deleting"
          @click="selectEvent(event)"
        >
          <span class="report-thumbnail">
            <img :src="event.image_url" alt="" />
            <span class="thumbnail-status" :data-tone="statusTone(event.analysis_status)"></span>
          </span>
          <span class="report-item-copy">
            <strong>{{ event.weapon_class_label }}</strong>
            <small>{{ formatDate(event.detected_at) }}</small>
            <span class="report-item-meta">
              <span>{{ Math.round(event.confidence * 100) }} % confianza</span>
              <span class="status-text" :data-tone="statusTone(event.analysis_status)">{{ event.analysis_status_label }}</span>
            </span>
          </span>
        </button>
      </div>
      </aside>

      <div v-if="selectedLoading" class="report-detail-skeleton" role="status" aria-label="Cargando detalle">
        <span></span><i></i><i></i>
      </div>
      <article v-else-if="selectedEvent" class="report-detail">
        <div class="report-detail-image">
          <img :src="selectedEvent.image_url" alt="Captura íntegra del evento seleccionado" />
          <span class="capture-label">EVIDENCIA VISUAL</span>
        </div>
        <div class="report-detail-body">
          <div class="report-detail-meta">
            <span class="status-pill" :data-tone="statusTone(selectedEvent.analysis_status)">
              {{ selectedEvent.analysis_status_label }}
            </span>
            <span class="confidence-label">Confianza <strong>{{ Math.round(selectedEvent.confidence * 100) }} %</strong></span>
          </div>
          <h2>{{ selectedEvent.weapon_class_label }}</h2>
          <p class="detail-timestamp">{{ formatDate(selectedEvent.detected_at) }}</p>
          <div class="report-text-block">
            <span class="section-kicker">Análisis del evento</span>
            <p>{{ selectedEvent.report_text || 'El análisis no produjo un reporte.' }}</p>
          </div>
          <div v-if="selectedEvent.suspects_number != null || selectedEvent.suspects_description" class="suspect-details">
            <div v-if="selectedEvent.suspects_number != null">
              <span class="section-kicker">Personas observadas</span>
              <strong>{{ selectedEvent.suspects_number }}</strong>
            </div>
            <div v-if="selectedEvent.suspects_description">
              <span class="section-kicker">Descripción del reporte</span>
              <p>{{ selectedEvent.suspects_description }}</p>
            </div>
          </div>
        </div>
      </article>
      <div v-else class="selection-placeholder">
        <span class="placeholder-orbit" aria-hidden="true"></span>
        <strong>Selecciona una incidencia</strong>
        <span>El detalle y la evidencia aparecerán aquí.</span>
      </div>
    </div>

    <div v-else-if="!errorMessage" class="empty-state-card">
      <div class="empty-state-art" aria-hidden="true">
        <svg viewBox="0 0 48 48">
          <path d="M12 7h17l8 8v26H12z"></path><path d="M28 7v9h9M18 24h13M18 30h13M18 36h8"></path>
        </svg>
      </div>
      <span class="section-kicker">Historial vacío</span>
      <h2>Todavía no hay reportes</h2>
      <p>Cuando se registren incidencias, podrás revisar aquí su evidencia y análisis.</p>
      <RouterLink class="primary-button link-button" to="/transmision">Ir a monitoreo</RouterLink>
    </div>
  </section>
</template>
