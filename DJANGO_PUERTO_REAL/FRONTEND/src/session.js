const roleRoutes = {
  JEFE: '/jefe/home',
  'Gerente de Tienda': '/jefe/home',
  EMPLEADO: '/empleado/home',
  CLIENTE: '/cliente/home',
}

export function roleRoute(role) {
  return Object.hasOwn(roleRoutes, role) ? roleRoutes[role] : '/'
}

export function readSession(storage) {
  try {
    const token = storage.getItem('authToken')
    const user = JSON.parse(storage.getItem('userData') || 'null')
    if (!token || !user || !Object.hasOwn(roleRoutes, user.rol)) return null
    return { token, user }
  } catch {
    return null
  }
}
