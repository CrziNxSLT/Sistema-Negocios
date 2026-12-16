import { Navigate } from 'react-router-dom'
import { readSession } from '../session'

export default function ProtectedRoute({ children, allowedRoles }) {
  const session = readSession(localStorage)
  if (!session) return <Navigate to="/" replace />
  if (allowedRoles && !allowedRoles.includes(session.user.rol)) {
    return <Navigate to="/home" replace />
  }
  return children
}
