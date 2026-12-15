const roleRoutes = {
  JEFE: '/jefe/home',
  'Gerente de Tienda': '/jefe/home',
  EMPLEADO: '/empleado/home',
  CLIENTE: '/cliente/home',
} as const

type Role = keyof typeof roleRoutes
type SessionUser = { rol: Role; [key: string]: unknown }
export type Session = { token: string; user: SessionUser }

function isRole(value: unknown): value is Role {
  return typeof value === 'string' && Object.hasOwn(roleRoutes, value)
}

export function roleRoute(role: unknown): string {
  return isRole(role) ? roleRoutes[role] : '/'
}

export function readSession(storage: Pick<Storage, 'getItem'>): Session | null {
  try {
    const token = storage.getItem('authToken')
    const user: unknown = JSON.parse(storage.getItem('userData') || 'null')
    if (!token || !user || typeof user !== 'object' || !('rol' in user) || !isRole(user.rol)) return null
    return { token, user: user as SessionUser }
  } catch {
    return null
  }
}
