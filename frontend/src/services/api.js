import { useSession } from '../stores/session.js'

const { setAuthenticated } = useSession()

export async function apiRequest(path, options = {}) {
  const { headers, credentials, ...requestOptions } = options
  let response
  try {
    response = await fetch(path, {
      ...requestOptions,
      credentials: credentials || 'include',
      headers: {
        'Content-Type': 'application/json',
        ...headers,
      },
    })
  } catch {
    throw new Error('No se pudo conectar con el servidor.')
  }

  if (response.status === 401 && path !== '/api/login') {
    setAuthenticated(false)
    window.location.assign('/login')
  }

  const responseText = await response.text()
  let data
  try {
    data = JSON.parse(responseText)
  } catch {
    if (response.ok) {
      throw new Error('El servidor devolvió una respuesta no válida.')
    }
  }

  if (!response.ok) {
    const message = typeof data?.error === 'string'
      ? data.error
      : 'No se pudo completar la solicitud.'
    throw new Error(message)
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    throw new Error('El servidor devolvió una respuesta no válida.')
  }
  return data
}

export function login(username, password) {
  return apiRequest('/api/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export function logout() {
  return apiRequest('/api/logout', { method: 'POST' })
}

export function getEvents() {
  return apiRequest('/api/events')
}

export function deleteEvents() {
  return apiRequest('/api/events', { method: 'DELETE' })
}

export function askChat(question, conversationId) {
  return apiRequest('/api/chat', {
    method: 'POST',
    body: JSON.stringify({ question, conversation_id: conversationId }),
  })
}

export function getChatHistory(conversationId) {
  return apiRequest(`/api/chat?conversation_id=${encodeURIComponent(conversationId)}`)
}

export function clearChatHistory(conversationId) {
  return apiRequest(`/api/chat?conversation_id=${encodeURIComponent(conversationId)}`, {
    method: 'DELETE',
  })
}

/**
 * Sube un archivo .mp4 al backend para iniciar el análisis (RF-2).
 * Usa XMLHttpRequest (en vez de fetch) porque necesita el evento
 * `progress` para mostrar el avance de la subida (RF-2.3).
 */
export function uploadVideoFile(file, onProgress) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('POST', '/api/streaming/source')
    request.withCredentials = true

    request.upload.addEventListener('progress', (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100))
      }
    })

    request.addEventListener('load', () => {
      let data
      try {
        data = JSON.parse(request.responseText)
      } catch {
        data = null
      }
      if (request.status === 401) {
        setAuthenticated(false)
        window.location.assign('/login')
        reject(new Error('Tu sesión ha caducado. Inicia sesión de nuevo.'))
        return
      }
      if (!data || typeof data !== 'object' || Array.isArray(data)) {
        reject(new Error(
          request.status >= 200 && request.status < 300
            ? 'El servidor devolvió una respuesta no válida.'
            : 'No se pudo subir el archivo.',
        ))
        return
      }
      if (request.status >= 200 && request.status < 300) {
        resolve(data)
      } else {
        const message = typeof data.error === 'string'
          ? data.error
          : 'No se pudo subir el archivo.'
        reject(new Error(message))
      }
    })

    request.addEventListener('error', () => {
      reject(new Error('No se pudo subir el archivo.'))
    })
    request.addEventListener('abort', () => {
      reject(new Error('La carga del archivo fue cancelada.'))
    })

    const formData = new FormData()
    formData.append('file', file)
    request.send(formData)
  })
}

export function deleteVideoSource() {
  return apiRequest('/api/streaming/source', { method: 'DELETE' })
}

export function createLiveSource(source) {
  return apiRequest('/api/streaming/source', {
    method: 'POST',
    body: JSON.stringify(source),
  })
}

export function getSourceStatus() {
  return apiRequest('/api/streaming/source/status')
}
