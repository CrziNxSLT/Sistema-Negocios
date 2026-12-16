export async function operacionesApi(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Token ${localStorage.getItem('authToken') || ''}`,
      ...options.headers,
    },
  })
  const data = await response.json()
  if (!response.ok) {
    const error = new Error(Object.values(data).flat().join(' ') || 'No se pudo completar la operación.')
    error.status = response.status
    throw error
  }
  return data
}
