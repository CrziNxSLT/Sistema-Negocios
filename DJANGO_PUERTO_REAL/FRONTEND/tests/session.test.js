import test from 'node:test'
import assert from 'node:assert/strict'
import { readSession, roleRoute } from '../src/session.js'
import { logout } from '../src/logout.js'

const storage = (values) => ({ getItem: (key) => values[key] ?? null })

test('reconoce los destinos de cada rol', () => {
  assert.equal(roleRoute('JEFE'), '/jefe/home')
  assert.equal(roleRoute('Gerente de Tienda'), '/jefe/home')
  assert.equal(roleRoute('EMPLEADO'), '/empleado/home')
  assert.equal(roleRoute('CLIENTE'), '/cliente/home')
  assert.equal(roleRoute('desconocido'), '/')
  assert.equal(roleRoute('__proto__'), '/')
})

test('rechaza sesiones incompletas o dañadas', () => {
  assert.equal(readSession(storage({})), null)
  assert.equal(readSession(storage({ authToken: 'x', userData: '{' })), null)
  assert.equal(readSession(storage({ authToken: 'x', userData: '{"rol":"OTRO"}' })), null)
  assert.equal(readSession(storage({ userData: '{"rol":"JEFE"}' })), null)
})

test('recupera una sesión válida', () => {
  assert.deepEqual(readSession(storage({ authToken: 'x', userData: '{"rol":"EMPLEADO"}' })),
    { token: 'x', user: { rol: 'EMPLEADO' } })
})

test('revoca el token y limpia la sesión local al salir', async () => {
  const values = { authToken: 'token-de-prueba', userData: '{"rol":"JEFE"}' }
  const fakeStorage = {
    getItem: (key) => values[key] ?? null,
    removeItem: (key) => { delete values[key] },
  }
  let request

  await logout(fakeStorage, async (url, options) => {
    request = { url, options }
    return { ok: true }
  })

  assert.equal(request.url, '/auth/api/logout/')
  assert.equal(request.options.headers.Authorization, 'Token token-de-prueba')
  assert.deepEqual(values, {})
})
