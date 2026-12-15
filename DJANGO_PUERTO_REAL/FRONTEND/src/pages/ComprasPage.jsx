import { useEffect, useState } from 'react'
import { operacionesApi as api } from '../operacionesApi'

const input = 'block w-full rounded bg-gray-800 p-2 text-white'
const boton = 'rounded bg-yellow-400 px-3 py-2 text-black disabled:opacity-40'
const pendienteGuardada = () => { try { return JSON.parse(sessionStorage.getItem('compraPendiente') || 'null') } catch { return null } }

function Proveedores({ lista, actualizar }) {
  const vacio = { nombre_proveedor: '', razon_social_proveedor: '', telefono_proveedor: '', cuit_proveedor: '', correo_proveedor: '' }
  const [form, setForm] = useState(vacio)
  const [id, setId] = useState(null)
  const [error, setError] = useState('')
  async function guardar(e) {
    e.preventDefault(); setError('')
    try {
      await api(`/api/compras/proveedores-operativos/${id ? `${id}/` : ''}`, { method: id ? 'PUT' : 'POST', body: JSON.stringify(form) })
      setForm(vacio); setId(null); actualizar()
    } catch (err) { setError(err.message) }
  }
  return <section className="space-y-3 rounded bg-gray-900 p-4">
    <h2 className="text-xl font-bold">Proveedores</h2>
    <ul>{lista.map(p => <li key={p.id_proveedor} className="flex justify-between border-b border-gray-700 py-2">
      {p.nombre_proveedor}<button className="text-yellow-300" onClick={() => { const { id_proveedor, ...resto } = p; setId(id_proveedor); setForm(resto) }}>Editar</button>
    </li>)}</ul>
    <form onSubmit={guardar} className="space-y-2">
      <h3>{id ? 'Editar proveedor' : 'Nuevo proveedor'}</h3>
      {Object.entries({ nombre_proveedor: 'Nombre', razon_social_proveedor: 'Razón social', telefono_proveedor: 'Teléfono', cuit_proveedor: 'CUIT / identificador', correo_proveedor: 'Correo' }).map(([k, label]) =>
        <label key={k} className="block">{label}<input className={input} required type={k === 'correo_proveedor' ? 'email' : 'text'} value={form[k]} onChange={e => setForm({ ...form, [k]: e.target.value })} /></label>)}
      {error && <p role="alert" className="text-red-300">{error}</p>}
      <button className={boton}>Guardar proveedor</button>
      {id && <button type="button" className="ml-3" onClick={() => { setId(null); setForm(vacio) }}>Cancelar</button>}
    </form>
  </section>
}

export default function ComprasPage({ inicial = 'compras' }) {
  const [compras, setCompras] = useState([])
  const [proveedores, setProveedores] = useState([])
  const [productos, setProductos] = useState([])
  const [q, setQ] = useState('')
  const [proveedor, setProveedor] = useState('')
  const [items, setItems] = useState([])
  const [version, setVersion] = useState(0)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [pendiente, setPendiente] = useState(pendienteGuardada)
  const [enviando, setEnviando] = useState(false)
  const [tab, setTab] = useState(inicial)
  useEffect(() => {
    const controller = new AbortController()
    Promise.all(['/api/compras/operaciones/', '/api/compras/proveedores-operativos/'].map(p => api(p, { signal: controller.signal })))
      .then(([c, p]) => { setCompras(c); setProveedores(p) }).catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    return () => controller.abort()
  }, [version])
  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => api(`/api/compras/catalogo-operativo/?q=${encodeURIComponent(q)}`, { signal: controller.signal })
      .then(setProductos).catch(e => { if (e.name !== 'AbortError') setError(e.message) }), 200)
    return () => { clearTimeout(timer); controller.abort() }
  }, [q])
  function agregar(p) {
    if (pendiente || items.some(x => x.producto === p.id)) return
    setItems([...items, { producto: p.id, nombre: p.nombre, cantidad: 1, precio: p.costo }])
  }
  async function crear() {
    if (enviando) return
    const data = pendiente || { clave: crypto.randomUUID(), proveedor: Number(proveedor),
      items: items.map(({ producto, cantidad, precio }) => ({ producto, cantidad: Number(cantidad), precio })) }
    sessionStorage.setItem('compraPendiente', JSON.stringify(data)); setPendiente(data)
    setEnviando(true); setError(''); setMensaje('')
    try {
      await api('/api/compras/operaciones/', { method: 'POST', body: JSON.stringify(data) })
      sessionStorage.removeItem('compraPendiente'); setPendiente(null); setItems([]); setProveedor(''); setMensaje('Compra creada.'); setVersion(v => v + 1)
    } catch (e) {
      if (e.status >= 400 && e.status < 500) { sessionStorage.removeItem('compraPendiente'); setPendiente(null); setError(e.message) }
      else setError('No se confirmó la compra. Reintenta la misma operación para evitar duplicados.')
    } finally { setEnviando(false) }
  }
  async function recibir(id) {
    if (enviando || !window.confirm(`¿Confirmas la recepción de la compra #${id}? Se actualizará el stock.`)) return
    setEnviando(true); setError(''); setMensaje('')
    try { await api(`/api/compras/operaciones/${id}/recibir/`, { method: 'POST', body: '{}' }); setMensaje('Recepción registrada.') }
    catch (e) { setError(e.status ? e.message : 'Revisa el estado de la compra antes de reintentar.') }
    finally { setEnviando(false); setVersion(v => v + 1) }
  }
  return <section className="space-y-5 text-gray-200">
    <h1 className="text-2xl font-bold text-white">Compras</h1>
    <div className="flex gap-4"><button onClick={() => setTab('compras')}>Compras</button><button onClick={() => setTab('proveedores')}>Proveedores</button></div>
    {error && <p role="alert" className="text-red-300">{error}</p>}{mensaje && <p role="status" className="text-green-300">{mensaje}</p>}
    {tab === 'proveedores' ? <Proveedores lista={proveedores} actualizar={() => setVersion(v => v + 1)} /> : <>
      <section className="space-y-3 rounded bg-gray-900 p-4"><h2 className="text-xl font-bold">Nueva compra</h2>
        {pendiente ? <button className={boton} disabled={enviando} onClick={crear}>Confirmar operación pendiente</button> : <>
          <label className="block">Proveedor<select className={input} value={proveedor} onChange={e => setProveedor(e.target.value)}>
            <option value="">Seleccionar</option>{proveedores.map(p => <option key={p.id_proveedor} value={p.id_proveedor}>{p.nombre_proveedor}</option>)}
          </select></label>
          <label className="block">Buscar producto<input className={input} value={q} onChange={e => setQ(e.target.value)} /></label>
          <ul className="max-h-40 overflow-auto">{productos.map(p => <li key={p.id} className="flex justify-between py-1">{p.nombre} · ${p.costo}<button className="text-yellow-300" onClick={() => agregar(p)} disabled={items.some(x => x.producto === p.id)}>Agregar</button></li>)}</ul>
          {items.map((x, i) => <div key={x.producto} className="flex flex-wrap items-end gap-2"><span>{x.nombre}</span>
            <label>Cantidad<input type="number" min="1" max="100000" className={input} value={x.cantidad} onChange={e => setItems(items.map((y, j) => j === i ? { ...y, cantidad: e.target.value } : y))} /></label>
            <label>Precio<input type="number" min="0.01" step="0.01" className={input} value={x.precio} onChange={e => setItems(items.map((y, j) => j === i ? { ...y, precio: e.target.value } : y))} /></label>
            <button onClick={() => setItems(items.filter((_, j) => j !== i))}>Quitar</button></div>)}
          <button className={boton} disabled={!proveedor || !items.length || enviando || items.some(x => !Number.isInteger(Number(x.cantidad)) || Number(x.cantidad) < 1 || !(Number(x.precio) > 0))} onClick={crear}>Crear compra</button>
        </>}
      </section>
      <h2 className="text-xl font-bold">Últimas compras</h2>
      {compras.map(c => <article key={c.id} className="rounded border border-gray-700 p-3"><strong>#{c.id} · {c.proveedor}</strong>
        <p>{c.estado} · ${c.total}</p><ul>{c.items.map((x, i) => <li key={i}>{x.producto} × {x.cantidad} · ${x.precio}</li>)}</ul>
        {c.estado === 'PENDIENTE' && <button className={boton} disabled={enviando} onClick={() => recibir(c.id)}>Recibir mercadería</button>}
      </article>)}
    </>}
  </section>
}
