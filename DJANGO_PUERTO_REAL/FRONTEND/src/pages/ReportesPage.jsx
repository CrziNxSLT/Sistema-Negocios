import { useState } from 'react'
import { operacionesApi as api } from '../operacionesApi'

function fechaLocal(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export default function ReportesPage() {
  const hoy = new Date()
  const [desde, setDesde] = useState(fechaLocal(new Date(hoy.getFullYear(), hoy.getMonth(), 1)))
  const [hasta, setHasta] = useState(fechaLocal(hoy))
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)
  async function consultar(e) {
    e.preventDefault(); setCargando(true); setError(''); setDatos(null)
    try { setDatos(await api(`/analisis/api/report/resumen/?desde=${desde}&hasta=${hasta}`)) }
    catch (err) { setError(err.message) } finally { setCargando(false) }
  }
  return <section className="space-y-4 text-gray-200"><h1 className="text-2xl font-bold text-white">Reportes</h1>
    <form onSubmit={consultar} className="flex flex-wrap items-end gap-3">
      <label>Desde<input type="date" required value={desde} onChange={e => setDesde(e.target.value)} className="block rounded bg-gray-800 p-2" /></label>
      <label>Hasta<input type="date" required min={desde} value={hasta} onChange={e => setHasta(e.target.value)} className="block rounded bg-gray-800 p-2" /></label>
      <button disabled={cargando} className="rounded bg-yellow-400 px-3 py-2 text-black">Consultar</button>
    </form>
    {error && <p role="alert" className="text-red-300">{error}</p>}
    {datos && <><div className="grid gap-3 md:grid-cols-2">
      {[['Ventas completadas', `$${datos.ventas}`, `${datos.tickets} tickets`], ['Compras recibidas', `$${datos.compras_recibidas}`, `${datos.compras} compras`]].map(([label, monto, detalle]) =>
        <article key={label} className="rounded bg-gray-900 p-4"><h2>{label}</h2><p className="text-2xl font-bold">{monto}</p><p>{detalle}</p></article>)}
    </div><h2 className="text-xl font-bold">Productos con mayores ventas</h2>
      {datos.productos.length ? <table className="w-full text-left"><thead><tr><th>Producto</th><th>Unidades</th><th>Total</th></tr></thead>
        <tbody>{datos.productos.map(p => <tr key={p.nombre} className="border-b border-gray-700"><td>{p.nombre}</td><td>{p.unidades}</td><td>${p.total}</td></tr>)}</tbody></table>
        : <p>No hay ventas en el período.</p>}
      <p className="text-sm text-gray-400">Las compras se agrupan por fecha de creación de la orden.</p>
    </>}
  </section>
}
