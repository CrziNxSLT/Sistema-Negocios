import { useEffect, useState } from 'react'
import { operacionesApi as api } from '../operacionesApi'

const vacio = { usuario: '', clave: '', nombre: '', apellido: '', email: '', dni: '', telefono: '' }
const campo = 'block w-full rounded bg-gray-800 p-2 text-white'

export function CatalogoClientePage() {
  const [q, setQ] = useState('')
  const [lista, setLista] = useState([])
  const [error, setError] = useState('')
  useEffect(() => {
    const c = new AbortController()
    const timer = setTimeout(() => api(`/api/fidelizacion/catalogo/?q=${encodeURIComponent(q)}`, { signal: c.signal })
      .then(setLista).catch(e => { if (e.name !== 'AbortError') setError(e.message) }), 200)
    return () => { clearTimeout(timer); c.abort() }
  }, [q])
  return <section className="space-y-3 text-gray-200"><h1 className="text-2xl font-bold text-white">Productos</h1>
    <label className="block">Buscar producto<input className={campo} value={q} onChange={e => { setQ(e.target.value); setError('') }} /></label>
    {error && <p role="alert">{error}</p>}
    <ul>{lista.map(p => <li key={p.id} className="border-b border-gray-700 py-2"><strong>{p.nombre}</strong> · ${p.precio}<p>{p.descripcion}</p></li>)}</ul>
  </section>
}

export function MiPerfilPage() {
  const [perfil, setPerfil] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { const c = new AbortController(); api('/api/fidelizacion/mi-perfil/', { signal: c.signal })
    .then(setPerfil).catch(e => { if (e.name !== 'AbortError') setError(e.message) }); return () => c.abort() }, [])
  return <section className="space-y-3"><h1 className="text-2xl font-bold text-white">Mi perfil</h1>
    {error && <p role="alert">{error}</p>}{perfil && <><p>{perfil.nombre} {perfil.apellido}</p><p>Usuario: {perfil.usuario}</p>
      <p>Correo: {perfil.email || 'Sin correo'}</p><p>Puntos disponibles: {perfil.puntos}</p></>}
  </section>
}

export function BuscarClientesPage() {
  const [q, setQ] = useState('')
  const [lista, setLista] = useState([])
  const [error, setError] = useState('')
  useEffect(() => {
    const c = new AbortController()
    if (q.trim().length < 2) { setLista([]); return () => c.abort() }
    const timer = setTimeout(() => api(`/api/ventas/pos/clientes/?q=${encodeURIComponent(q)}`, { signal: c.signal })
      .then(setLista).catch(e => { if (e.name !== 'AbortError') setError(e.message) }), 200)
    return () => { clearTimeout(timer); c.abort() }
  }, [q])
  return <section className="space-y-3"><h1 className="text-2xl font-bold text-white">Buscar clientes</h1>
    <label className="block">Nombre o usuario<input className={campo} value={q} onChange={e => { setQ(e.target.value); setError('') }} /></label>
    {error && <p role="alert">{error}</p>}<ul>{lista.map(c => <li key={c.id}>{c.nombre}</li>)}</ul>
  </section>
}

export default function ClientesPage() {
  const [lista, setLista] = useState([])
  const [q, setQ] = useState('')
  const [form, setForm] = useState(vacio)
  const [id, setId] = useState(null)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [version, setVersion] = useState(0)
  const [enviando, setEnviando] = useState(false)
  useEffect(() => {
    const c = new AbortController()
    const timer = setTimeout(() => api(`/api/fidelizacion/gestion-clientes/?q=${encodeURIComponent(q)}`, { signal: c.signal })
      .then(setLista).catch(e => { if (e.name !== 'AbortError') setError(e.message) }), 200)
    return () => { clearTimeout(timer); c.abort() }
  }, [q, version])
  async function guardar(e) {
    e.preventDefault(); if (enviando) return
    setEnviando(true); setError(''); setMensaje('')
    const datos = id ? Object.fromEntries(Object.entries(form).filter(([k]) => !['usuario', 'clave'].includes(k))) : form
    try {
      await api(`/api/fidelizacion/gestion-clientes/${id ? `${id}/` : ''}`, { method: id ? 'PUT' : 'POST', body: JSON.stringify(datos) })
      setForm(vacio); setId(null); setMensaje('Cliente guardado.'); setVersion(v => v + 1)
    } catch (err) { setError(err.status ? err.message : 'No se confirmó el guardado. Busca el cliente antes de repetirlo.') }
    finally { setEnviando(false) }
  }
  return <section className="space-y-4 text-gray-200"><h1 className="text-2xl font-bold text-white">Clientes</h1>
    <label className="block">Buscar por nombre, usuario o DNI<input className={campo} value={q} onChange={e => setQ(e.target.value)} /></label>
    {error && <p role="alert" className="text-red-300">{error}</p>}{mensaje && <p role="status">{mensaje}</p>}
    <ul>{lista.map(c => <li key={c.id} className="flex flex-wrap justify-between gap-2 border-b border-gray-700 py-2">
      <span>{c.nombre} {c.apellido} · {c.usuario} · {c.puntos} puntos</span>
      <button className="text-yellow-300" onClick={() => { setId(c.id); setForm({ ...vacio, ...c, clave: '' }); setMensaje(''); setError('') }}>Editar</button>
    </li>)}</ul>
    <form onSubmit={guardar} className="space-y-3 rounded bg-gray-900 p-4"><h2 className="text-xl font-bold">{id ? 'Editar cliente' : 'Nuevo cliente'}</h2>
      {Object.entries(id ? { nombre: 'Nombre', apellido: 'Apellido', email: 'Correo', dni: 'DNI', telefono: 'Teléfono' } :
        { usuario: 'Usuario', clave: 'Clave inicial', nombre: 'Nombre', apellido: 'Apellido', email: 'Correo', dni: 'DNI', telefono: 'Teléfono' }).map(([k, label]) =>
        <label key={k} className="block">{label}<input className={campo} type={k === 'clave' ? 'password' : k === 'email' ? 'email' : 'text'}
          autoComplete={k === 'clave' ? 'new-password' : 'off'} required={['usuario', 'clave', 'nombre'].includes(k)} value={form[k]}
          onChange={e => setForm({ ...form, [k]: e.target.value })} /></label>)}
      <button disabled={enviando} className="rounded bg-yellow-400 px-3 py-2 text-black">Guardar cliente</button>
      {id && <button type="button" className="ml-3" onClick={() => { setId(null); setForm(vacio) }}>Cancelar</button>}
    </form>
  </section>
}
