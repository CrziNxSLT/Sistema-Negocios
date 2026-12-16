import { useEffect, useRef, useState } from 'react'

const base = '/api/ventas/pos/'
const money = cents => (cents / 100).toFixed(2)
const cents = value => {
  if (!/^\d+(\.\d{1,2})?$/.test(String(value))) return null
  const [whole, fraction = ''] = String(value).split('.')
  const result = Number(whole) * 100 + Number(fraction.padEnd(2, '0'))
  return Number.isSafeInteger(result) ? result : null
}

function ventaPendiente() {
  try { return JSON.parse(sessionStorage.getItem('posPendiente') || 'null') }
  catch { return null }
}

async function api(path, options = {}) {
  const response = await fetch(base + path, {
    ...options,
    headers: { 'Content-Type': 'application/json', Authorization: `Token ${localStorage.getItem('authToken') || ''}`, ...options.headers },
  })
  const data = await response.json()
  if (!response.ok) {
    const error = new Error(Object.values(data).flat().join(' ') || 'No se pudo completar la operación.')
    error.status = response.status
    throw error
  }
  return data
}

export default function PuntoVenta() {
  const [caja, setCaja] = useState(null)
  const [productos, setProductos] = useState([])
  const [clientes, setClientes] = useState([])
  const [busqueda, setBusqueda] = useState('')
  const [busquedaCliente, setBusquedaCliente] = useState('')
  const [cliente, setCliente] = useState(null)
  const [carrito, setCarrito] = useState([])
  const [efectivo, setEfectivo] = useState('')
  const [revision, setRevision] = useState(false)
  const [pendiente, setPendiente] = useState(false)
  const [incierto, setIncierto] = useState(false)
  const [mensaje, setMensaje] = useState('')
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  const [recuperacion, setRecuperacion] = useState(ventaPendiente)
  const operacion = useRef(null)
  const enviando = useRef(false)

  useEffect(() => {
    const controller = new AbortController()
    api('', { signal: controller.signal }).then(data => setCaja(data.caja))
      .catch(e => { if (e.name !== 'AbortError') { setCaja(null); setError(e.message) } })
    return () => controller.abort()
  }, [version])

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api(`catalogo/?q=${encodeURIComponent(busqueda)}`, { signal: controller.signal })
        .then(setProductos).catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    }, 250)
    return () => { clearTimeout(timer); controller.abort() }
  }, [busqueda, version])

  useEffect(() => {
    if (busquedaCliente.trim().length < 2) { setClientes([]); return }
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api(`clientes/?q=${encodeURIComponent(busquedaCliente)}`, { signal: controller.signal })
        .then(setClientes).catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    }, 250)
    return () => { clearTimeout(timer); controller.abort() }
  }, [busquedaCliente])

  const total = carrito.reduce((sum, p) => sum + p.centavos * p.cantidad, 0)
  const recibido = cents(efectivo)
  const listo = Boolean(caja && cliente && carrito.length && recibido !== null && recibido >= total && total <= 9999999999)

  function agregar(producto) {
    if (revision || incierto) return
    const centavos = cents(producto.precio)
    if (centavos === null) return
    setCarrito(actual => {
      const existente = actual.find(p => p.id === producto.id)
      if (existente) return actual.map(p => p.id === producto.id
        ? { ...p, cantidad: Math.min(p.cantidad + 1, p.stock) } : p)
      return [...actual, { ...producto, centavos, cantidad: 1 }]
    })
    setMensaje('')
  }

  function cambiarCantidad(id, cantidad) {
    setCarrito(actual => actual.map(p => p.id === id
      ? { ...p, cantidad: Math.max(1, Math.min(p.stock, Math.trunc(Number(cantidad)) || 1)) } : p))
  }

  function abrirRevision() {
    setError('')
    if (!listo) return
    operacion.current = crypto.randomUUID()
    setRevision(true)
  }

  async function cobrar(datos = null) {
    if (enviando.current) return
    const solicitud = datos || {
      clave: operacion.current, cliente: cliente.id,
      items: carrito.map(p => ({ producto: p.id, cantidad: p.cantidad })),
      efectivo: money(recibido), total_esperado: money(total),
    }
    sessionStorage.setItem('posPendiente', JSON.stringify(solicitud))
    enviando.current = true
    setPendiente(true)
    setError('')
    try {
      const venta = await api('', { method: 'POST', body: JSON.stringify(solicitud) })
      sessionStorage.removeItem('posPendiente')
      setRecuperacion(null)
      setMensaje(`Venta #${venta.id_venta} registrada. Vuelto $ ${venta.vuelto}.`)
      setCarrito([]); setCliente(null); setBusquedaCliente(''); setEfectivo('')
      setRevision(false); setIncierto(false); operacion.current = null
      setVersion(v => v + 1)
    } catch (e) {
      if (!e.status || e.status >= 500) {
        setIncierto(true)
        setRecuperacion(solicitud)
        setError('No se pudo confirmar el resultado. Reintenta esta misma operación para consultar su estado.')
      } else {
        sessionStorage.removeItem('posPendiente')
        setRecuperacion(null)
        setIncierto(false); setRevision(false); operacion.current = null
        setError(e.message)
      }
    } finally {
      enviando.current = false
      setPendiente(false)
    }
  }

  const button = 'rounded bg-yellow-400 px-3 py-2 font-semibold text-gray-950 disabled:opacity-40'
  const input = 'rounded border border-gray-600 bg-gray-900 px-3 py-2 text-white'
  if (recuperacion) return <section className="space-y-4 text-gray-200">
    <h1 className="text-3xl font-bold">Venta pendiente de confirmar</h1>
    <p>Consulta la misma operación antes de registrar otra venta.</p>
    {error && <p role="alert">{error}</p>}
    <button className={button} disabled={pendiente} onClick={() => cobrar(recuperacion)}>Consultar y reintentar</button>
  </section>
  return <section className="space-y-5 text-gray-200">
    <h1 className="text-3xl font-bold text-white">Punto de venta</h1>
    <p>Venta en efectivo · {caja ? `Caja #${caja}` : 'Se requiere una caja abierta'}</p>
    {error && <p role="alert" className="text-red-300">{error}</p>}
    {mensaje && <p role="status" className="text-green-300">{mensaje}</p>}
    {!caja && <button className={button} onClick={() => { setError(''); setVersion(v => v + 1) }}>Consultar caja</button>}
    <div className="grid gap-6 xl:grid-cols-2">
      <div className="space-y-3">
        <label className="block">Buscar producto
          <input className={`mt-1 block w-full ${input}`} value={busqueda} onChange={e => setBusqueda(e.target.value)} disabled={revision} />
        </label>
        <ul className="max-h-80 space-y-2 overflow-auto">
          {productos.map(p => <li key={p.id} className="flex items-center justify-between gap-2 rounded bg-gray-800 p-3">
            <span>{p.nombre} · $ {p.precio} · Stock {p.stock}</span>
            <button className={button} disabled={revision || !caja} onClick={() => agregar(p)}>Agregar</button>
          </li>)}
          {!productos.length && <li>Sin productos disponibles.</li>}
        </ul>
      </div>
      <div className="space-y-3 rounded bg-gray-800 p-4">
        <h2 className="text-xl font-bold text-white">Carrito</h2>
        <label className="block">Buscar cliente
          <input className={`mt-1 block w-full ${input}`} value={busquedaCliente} disabled={revision}
            onChange={e => { setBusquedaCliente(e.target.value); setCliente(null) }} />
        </label>
        {cliente && <p>Cliente: {cliente.nombre}</p>}
        {!cliente && <ul>{clientes.map(c => <li key={c.id}><button className="underline" disabled={revision}
          onClick={() => { setCliente(c); setClientes([]) }}>{c.nombre}</button></li>)}</ul>}
        <ul className="space-y-2">{carrito.map(p => <li key={p.id} className="flex flex-wrap items-center gap-2">
          <span className="grow">{p.nombre} · $ {money(p.centavos * p.cantidad)}</span>
          <input aria-label={`Cantidad de ${p.nombre}`} className={`w-20 ${input}`} type="number" min="1" max={p.stock}
            value={p.cantidad} disabled={revision} onChange={e => cambiarCantidad(p.id, e.target.value)} />
          <button disabled={revision} className="underline" onClick={() => setCarrito(a => a.filter(x => x.id !== p.id))}>Quitar</button>
        </li>)}</ul>
        <p className="text-xl font-bold">Total $ {money(total)}</p>
        <label className="block">Efectivo recibido
          <input className={`mt-1 block w-full ${input}`} inputMode="decimal" value={efectivo} disabled={revision}
            onChange={e => setEfectivo(e.target.value)} placeholder="0.00" />
        </label>
        {recibido !== null && recibido >= total && <p>Vuelto $ {money(recibido - total)}</p>}
        <button className={button} disabled={!listo || revision} onClick={abrirRevision}>Revisar cobro</button>
        <button className="ml-2 underline" disabled={revision} onClick={() => {
          setCarrito([]); setError(''); setVersion(v => v + 1)
        }}>Actualizar catálogo y vaciar carrito</button>
      </div>
    </div>
    {revision && <div role="dialog" aria-modal="true" aria-labelledby="confirmar-titulo" className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="space-y-4 rounded bg-gray-800 p-6 text-white">
        <h2 id="confirmar-titulo" className="text-xl font-bold">Confirmar venta en efectivo</h2>
        <p>Cliente {cliente?.nombre} · Total $ {money(total)}</p>
        <p>Recibido $ {money(recibido)} · Vuelto $ {money(recibido - total)}</p>
        {incierto && <p role="alert" className="text-red-300">{error}</p>}
        <button className={button} disabled={pendiente} onClick={() => cobrar()}>{pendiente ? 'Registrando…' : incierto ? 'Reintentar la misma venta' : 'Confirmar venta'}</button>
        <button className="ml-3 underline" disabled={pendiente || incierto} onClick={() => setRevision(false)}>Volver</button>
      </div>
    </div>}
  </section>
}

