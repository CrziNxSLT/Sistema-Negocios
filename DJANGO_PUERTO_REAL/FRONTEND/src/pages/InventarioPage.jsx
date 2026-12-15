import { useEffect, useState } from 'react'
import { operacionesApi } from '../operacionesApi'

function puedeAjustar() {
  try { return ['JEFE', 'Gerente de Tienda'].includes(JSON.parse(localStorage.getItem('userData') || '{}')?.rol) }
  catch { return false }
}

export default function InventarioPage() {
  const [busqueda, setBusqueda] = useState('')
  const [pagina, setPagina] = useState(1)
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [seleccion, setSeleccion] = useState(null)
  const [cantidad, setCantidad] = useState('')
  const [motivo, setMotivo] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => {
      operacionesApi(`/api/stock/inventario/?q=${encodeURIComponent(busqueda)}&page=${pagina}`, { signal: controller.signal })
        .then(setDatos).catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    }, 200)
    return () => { clearTimeout(timer); controller.abort() }
  }, [busqueda, pagina, version])

  async function ajustar(event) {
    event.preventDefault()
    if (enviando || !seleccion || !window.confirm(`¿Registrar un ajuste de ${cantidad} unidades para ${seleccion.producto}, lote ${seleccion.lote}?`)) return
    setEnviando(true); setError(''); setMensaje('')
    try {
      await operacionesApi('/api/stock/inventario/ajuste/', { method: 'POST',
        body: JSON.stringify({ stock: seleccion.id, cantidad: Number(cantidad), motivo }) })
      setMensaje('Ajuste registrado.'); setSeleccion(null); setCantidad(''); setMotivo('')
    } catch (e) {
      setError(e.status ? e.message : 'No se pudo confirmar el ajuste. Revisa el inventario antes de repetirlo.')
      setSeleccion(null)
    } finally { setEnviando(false); setVersion(v => v + 1) }
  }

  return <section className="space-y-4 text-gray-200">
    <h1 className="text-2xl font-bold text-white">Inventario</h1>
    <label className="block">Buscar producto o código
      <input className="block w-full rounded bg-gray-800 p-2" value={busqueda}
        onChange={e => { setBusqueda(e.target.value); setPagina(1); setError('') }} />
    </label>
    {error && <p role="alert" className="text-red-300">{error}</p>}
    {mensaje && <p role="status" className="text-green-300">{mensaje}</p>}
    <div className="overflow-x-auto"><table className="w-full text-left">
      <thead><tr className="border-b border-gray-600"><th>Producto</th><th>Lote</th><th>Unidades</th><th>Estado</th><th /></tr></thead>
      <tbody>{datos?.results.map(s => <tr key={s.id} className="border-b border-gray-700">
        <td className="py-2">{s.producto}</td><td>{s.lote}</td><td>{s.cantidad}</td>
        <td>{s.cantidad <= s.umbral ? 'Stock bajo' : 'Disponible'}</td>
        <td>{puedeAjustar() && <button className="text-yellow-300" onClick={() => { setSeleccion(s); setCantidad(''); setMotivo(''); setError(''); setMensaje('') }}>Ajustar</button>}</td>
      </tr>)}</tbody>
    </table></div>
    {datos && !datos.results.length && <p>No hay lotes para mostrar.</p>}
    <div className="flex items-center gap-4">
      <button disabled={pagina <= 1} onClick={() => setPagina(p => p - 1)} className="disabled:opacity-40">Anterior</button>
      <span>Página {pagina}</span>
      <button disabled={!datos?.next} onClick={() => setPagina(p => p + 1)} className="disabled:opacity-40">Siguiente</button>
    </div>
    {seleccion && <form onSubmit={ajustar} className="space-y-3 rounded bg-gray-800 p-4">
      <h2 className="font-bold">Ajustar {seleccion.producto} · lote {seleccion.lote}</h2>
      <label className="block">Cambio de unidades, positivo o negativo
        <input type="number" min="-100000" max="100000" step="1" required value={cantidad} onChange={e => setCantidad(e.target.value)} className="block rounded bg-gray-900 p-2" />
      </label>
      <label className="block">Motivo
        <input required maxLength="300" value={motivo} onChange={e => setMotivo(e.target.value)} className="block w-full rounded bg-gray-900 p-2" />
      </label>
      <button disabled={enviando} className="rounded bg-yellow-400 px-4 py-2 text-black">Registrar ajuste</button>
      <button type="button" onClick={() => setSeleccion(null)} className="ml-4">Cancelar</button>
    </form>}
  </section>
}
