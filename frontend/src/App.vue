<script setup>
import { useRouter } from 'vue-router'

import { logout } from './services/api.js'
import { useSession } from './stores/session.js'

const router = useRouter()
const { isAuthenticated, setAuthenticated } = useSession()

async function handleLogout() {
  try {
    await logout()
  } finally {
    setAuthenticated(false)
    await router.push('/login')
  }
}
</script>

<template>
  <div class="app-shell">
    <header v-if="isAuthenticated" class="topbar">
      <RouterLink class="brand" to="/transmision">
        <span class="brand-mark" aria-hidden="true">
          <span class="brand-mark-core"></span>
        </span>
        <span class="brand-copy">
          <strong>Seguridad escolar</strong>
          <small>Centro de operaciones</small>
        </span>
      </RouterLink>
      <nav class="primary-nav" aria-label="Navegación principal">
        <RouterLink class="nav-link" to="/transmision">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <rect x="3" y="5" width="13" height="14" rx="2"></rect>
            <path d="m16 10 5-3v10l-5-3"></path>
          </svg>
          <span>Transmisión</span>
        </RouterLink>
        <RouterLink class="nav-link" to="/reportes">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M5 4h14v16H5z"></path>
            <path d="M8 8h8M8 12h8M8 16h5"></path>
          </svg>
          <span>Reportes</span>
        </RouterLink>
        <RouterLink class="nav-link" to="/chatbot">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2v-6.5A7.5 7.5 0 1 1 20 11.5Z"></path>
            <path d="M8 11h.01M12 11h.01M16 11h.01"></path>
          </svg>
          <span>Chatbot</span>
        </RouterLink>
      </nav>
      <div class="account-actions">
        <span class="session-label"><span></span> Sesión activa</span>
        <button class="logout-button" type="button" @click="handleLogout">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M10 17l5-5-5-5M15 12H3"></path>
            <path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"></path>
          </svg>
          <span>Cerrar sesión</span>
        </button>
      </div>
    </header>
    <main class="app-main" :class="{ 'content-shell': isAuthenticated }">
      <RouterView v-slot="{ Component }">
        <Transition name="view-transition" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </main>
  </div>
</template>
