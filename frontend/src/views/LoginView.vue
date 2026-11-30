<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { login } from '../services/api.js'
import { useSession } from '../stores/session.js'

const username = ref('')
const password = ref('')
const errorMessage = ref('')
const loading = ref(false)
const route = useRoute()
const router = useRouter()
const { setAuthenticated } = useSession()

async function submitLogin() {
  errorMessage.value = ''
  loading.value = true
  try {
    await login(username.value, password.value)
    setAuthenticated(true)
    const destination = typeof route.query.redirect === 'string'
      ? route.query.redirect
      : '/transmision'
    await router.push(destination)
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <section class="login-page">
    <div class="login-panel">
      <RouterLink class="login-brand" to="/login" aria-label="Seguridad escolar, acceso">
        <span class="brand-mark" aria-hidden="true"><span class="brand-mark-core"></span></span>
        <span class="brand-copy">
          <strong>Seguridad escolar</strong>
          <small>Centro de operaciones</small>
        </span>
      </RouterLink>

      <div class="login-content">
        <div class="eyebrow"><span class="eyebrow-line"></span> Control de acceso</div>
        <h1>Una mirada clara.<br /><span>Un entorno protegido.</span></h1>
        <p class="login-intro">
          Ingresa para consultar la transmisión, revisar incidencias y acceder
          a los reportes del centro.
        </p>

        <form class="login-form" :aria-busy="loading" @submit.prevent="submitLogin">
          <div class="form-field">
            <label for="username">Usuario</label>
            <div class="input-shell">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <circle cx="12" cy="8" r="3.5"></circle>
                <path d="M5 20a7 7 0 0 1 14 0"></path>
              </svg>
              <input
                id="username"
                v-model="username"
                name="username"
                autocomplete="username"
                placeholder="Ingresa tu usuario"
                required
              />
            </div>
          </div>

          <div class="form-field">
            <label for="password">Contraseña</label>
            <div class="input-shell">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <rect x="4" y="10" width="16" height="11" rx="2"></rect>
                <path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3"></path>
              </svg>
              <input
                id="password"
                v-model="password"
                name="password"
                type="password"
                autocomplete="current-password"
                placeholder="Ingresa tu contraseña"
                required
              />
            </div>
          </div>

          <div v-if="errorMessage" class="feedback-banner feedback-error" role="alert">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="12" cy="12" r="9"></circle>
              <path d="M12 8v5M12 16.5h.01"></path>
            </svg>
            <span>{{ errorMessage }}</span>
          </div>

          <button class="primary-button login-submit" type="submit" :disabled="loading">
            <span v-if="loading" class="button-spinner" aria-hidden="true"></span>
            <span>{{ loading ? 'Verificando acceso…' : 'Ingresar al centro' }}</span>
            <svg v-if="!loading" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M5 12h14M13 6l6 6-6 6"></path>
            </svg>
          </button>
        </form>
        <p class="login-footnote">
          <span class="footnote-mark" aria-hidden="true"></span>
          Acceso reservado a personal autorizado.
        </p>
      </div>
    </div>
    <aside class="login-visual" aria-hidden="true">
      <div class="visual-grid"></div>
      <div class="visual-orbit orbit-outer"></div>
      <div class="visual-orbit orbit-middle"></div>
      <div class="visual-orbit orbit-inner"></div>
      <div class="visual-crosshair"></div>
      <div class="visual-sweep"></div>
      <div class="visual-center"><span></span></div>
      <div class="visual-caption">
        <span class="eyebrow">Plataforma de monitoreo</span>
        <h2>Información para<br />actuar con contexto.</h2>
        <p>Transmisión, incidencias y consultas en un espacio de trabajo unificado.</p>
        <div class="visual-capabilities">
          <span>01 <b>Monitoreo</b></span>
          <span>02 <b>Reportes</b></span>
          <span>03 <b>Consultas</b></span>
        </div>
      </div>
    </aside>
  </section>
</template>
