<script setup>
import { nextTick, onMounted, ref } from 'vue'

import { askChat, clearChatHistory, getChatHistory } from '../services/api.js'

const GREETING = { role: 'assistant', text: 'Puedo responder preguntas sobre los reportes de seguridad registrados.' }

// La conversación se conserva en localStorage para que el historial
// guardado en la base de datos siga siendo consultable tras recargar la
// página (POC mínimo, sin login por conversación).
let conversationId = localStorage.getItem('chat_conversation_id')
if (!conversationId) {
  conversationId = crypto.randomUUID()
  localStorage.setItem('chat_conversation_id', conversationId)
}

const messages = ref([GREETING])
const question = ref('')
const historyLoading = ref(true)
const historyError = ref('')
const loading = ref(false)
const clearing = ref(false)
const confirmClear = ref(false)
const errorMessage = ref('')
const chatLog = ref(null)
let lastQuestion = ''

function formatTime(value) {
  if (!value) return ''
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? ''
    : new Intl.DateTimeFormat('es', { hour: '2-digit', minute: '2-digit' }).format(date)
}

async function loadHistory() {
  historyLoading.value = true
  historyError.value = ''
  try {
    const { messages: history } = await getChatHistory(conversationId)
    if (history.length) {
      messages.value = history.map((message) => ({
        role: message.role,
        text: message.content,
        createdAt: message.created_at,
      }))
    }
  } catch (error) {
    historyError.value = error.message
  } finally {
    historyLoading.value = false
    await nextTick()
    chatLog.value?.scrollTo({ top: chatLog.value.scrollHeight, behavior: 'auto' })
  }
}

onMounted(loadHistory)

async function sendQuestion(value = question.value) {
  const text = value.trim()
  if (!text || loading.value || clearing.value || historyLoading.value) return
  lastQuestion = text
  if (value === question.value) {
    messages.value.push({ role: 'user', text, createdAt: new Date().toISOString() })
    question.value = ''
  }
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await askChat(text, conversationId)
    messages.value.push({
      role: 'assistant',
      text: response.answer,
      createdAt: new Date().toISOString(),
    })
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
    await nextTick()
    chatLog.value?.scrollTo({ top: chatLog.value.scrollHeight, behavior: 'smooth' })
  }
}

function requestClearChat() {
  confirmClear.value = true
}

async function clearChat() {
  if (clearing.value || loading.value || historyLoading.value) return
  confirmClear.value = false
  clearing.value = true
  errorMessage.value = ''
  historyError.value = ''
  try {
    await clearChatHistory(conversationId)
    messages.value = [GREETING]
    question.value = ''
    lastQuestion = ''
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    clearing.value = false
  }
}
</script>

<template>
  <section class="screen-view chat-page">
    <header class="page-heading">
      <div class="heading-copy">
        <div class="eyebrow"><span class="eyebrow-line"></span> Consultas operativas</div>
        <h1>Asistente de reportes</h1>
        <p class="page-subtitle">Explora el historial de incidencias con preguntas en lenguaje natural.</p>
      </div>
      <button
        type="button"
        class="danger-button"
        :disabled="clearing || loading || historyLoading || !messages.length"
        @click="requestClearChat"
      >
        Limpiar conversación
      </button>
    </header>

    <div v-if="confirmClear" class="confirmation-banner" role="alert">
      <div>
        <strong>¿Limpiar esta conversación?</strong>
        <span>Se eliminará el historial de este chat. Los reportes no se modificarán.</span>
      </div>
      <div class="confirmation-actions">
        <button class="secondary-button" type="button" :disabled="clearing" @click="confirmClear = false">Cancelar</button>
        <button class="danger-button" type="button" :disabled="clearing" @click="clearChat">
          {{ clearing ? 'Limpiando…' : 'Confirmar limpieza' }}
        </button>
      </div>
    </div>

    <div class="chat-layout">
      <section class="chat-card" aria-label="Conversación de reportes">
        <header class="chat-card-header">
          <div class="assistant-avatar" aria-hidden="true">
            <svg viewBox="0 0 24 24">
              <path d="M12 3v3M5.6 5.6l2.1 2.1m8.6 0 2.1-2.1M4 13h16M6 9h12v10H6z"></path>
              <path d="M9 14h.01M15 14h.01M9 17h6"></path>
            </svg>
          </div>
          <div class="chat-card-title">
            <strong>Consultas sobre incidencias</strong>
            <span>Respuestas basadas en los reportes registrados</span>
          </div>
          <span class="chat-mode-label"><span></span> Solo lectura</span>
        </header>

        <div ref="chatLog" class="chat-log" aria-live="polite" :aria-busy="historyLoading">
          <div v-if="historyLoading" class="chat-loading" role="status">
            <span class="skeleton-block"></span>
            <span class="skeleton-block"></span>
            <span>Cargando conversación…</span>
          </div>
          <template v-else>
            <div v-for="(message, index) in messages" :key="index" class="message-row" :class="message.role">
              <span class="message-avatar" aria-hidden="true">{{ message.role === 'assistant' ? 'A' : 'T' }}</span>
              <div class="message-content">
                <div class="message-meta">
                  <strong>{{ message.role === 'assistant' ? 'Asistente' : 'Tú' }}</strong>
                  <time v-if="formatTime(message.createdAt)" :datetime="message.createdAt">
                    {{ formatTime(message.createdAt) }}
                  </time>
                </div>
                <div class="message" :class="message.role">{{ message.text }}</div>
              </div>
            </div>
            <div v-if="loading" class="message-row assistant">
              <span class="message-avatar" aria-hidden="true">A</span>
              <div class="message-content">
                <div class="message-meta"><strong>Asistente</strong></div>
                <div class="message assistant typing">
                  Analizando reportes<span class="typing-dots" aria-hidden="true"><i></i><i></i><i></i></span>
                </div>
              </div>
            </div>
          </template>
        </div>

        <div v-if="historyError" class="feedback-banner feedback-error chat-feedback" role="alert">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="12" cy="12" r="9"></circle><path d="M12 8v5M12 16.5h.01"></path>
          </svg>
          <span>No se pudo cargar el historial: {{ historyError }}</span>
          <button class="text-button" type="button" @click="loadHistory">Reintentar</button>
        </div>
        <div v-if="errorMessage" class="feedback-banner feedback-error chat-feedback" role="alert">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="12" cy="12" r="9"></circle><path d="M12 8v5M12 16.5h.01"></path>
          </svg>
          <span>{{ errorMessage }}</span>
          <button class="text-button" type="button" @click="sendQuestion(lastQuestion)">Reintentar</button>
        </div>

        <form class="chat-form" @submit.prevent="sendQuestion()">
          <label class="sr-only" for="question">Pregunta sobre los reportes</label>
          <input
            id="question"
            v-model="question"
            placeholder="Ej.: ¿Cuántas incidencias hubo hoy?"
            :disabled="loading || clearing || historyLoading"
          />
          <button class="primary-button" type="submit" :disabled="loading || clearing || historyLoading || !question.trim()">
            {{ loading ? 'Consultando…' : 'Enviar consulta' }}
            <svg v-if="!loading" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 12h15M13 6l6 6-6 6"></path>
            </svg>
          </button>
        </form>
        <p class="chat-disclaimer">
          Las preguntas y los datos pertinentes del historial se envían a un servicio externo de análisis.
        </p>
      </section>

      <aside class="chat-context">
        <div class="context-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24">
            <path d="M12 3 4 7v5c0 5 3.4 8.1 8 9 4.6-.9 8-4 8-9V7z"></path>
            <path d="m9 12 2 2 4-4"></path>
          </svg>
        </div>
        <span class="section-kicker">Sobre las consultas</span>
        <h2>Información con contexto</h2>
        <p>El asistente responde a partir de las incidencias registradas. Verifica los datos en el reporte original antes de actuar.</p>
        <div class="context-divider"></div>
        <div class="context-note">
          <span class="context-note-number">01</span>
          <div><strong>Consulta puntual</strong><span>Cada pregunta se analiza de forma independiente.</span></div>
        </div>
        <div class="context-note">
          <span class="context-note-number">02</span>
          <div><strong>Historial local</strong><span>La conversación se conserva en esta aplicación hasta que la limpies.</span></div>
        </div>
      </aside>
    </div>
  </section>
</template>
