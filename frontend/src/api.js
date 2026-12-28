export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export async function api(path, { body, token } = {}) {
  const headers = {}
  const isForm = body instanceof FormData
  if (body && !isForm) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  const response = await fetch(API_URL + path, {
    method: body ? 'POST' : 'GET',
    headers,
    body: body && (isForm ? body : JSON.stringify(body)),
  }).catch(() => {
    throw new Error('The server could not be reached. Try again.')
  })
  const data = await response.json().catch(() => ({}))
  if (response.ok) return data
  // A string is our own message; a list is FastAPI's input validation.
  const message =
    typeof data.detail === 'string'
      ? data.detail
      : path.startsWith('/auth/')
        ? 'Enter a valid email and a password of 8 to 128 characters.'
        : 'The request was not valid.'
  throw Object.assign(new Error(message), { status: response.status })
}
