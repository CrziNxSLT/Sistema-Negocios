import { Navigate } from 'react-router-dom'
import { readSession, roleRoute } from '../session'

export default function RoleBasedRedirect() {
  const session = readSession(localStorage)
  return <Navigate to={roleRoute(session?.user.rol)} replace />
}
