import { useEffect, useState } from 'react'
import { operacionesApi as api } from '../operacionesApi'

const ruta = '/api/stock/gestion-productos/'
const rutaCategorias = '/api/stock/gestion-categorias/'
const input = 'mt-1 block w-full rounded border border-gray-600 bg-gray-900 p-2 text-white [color-scheme:dark]'
const boton = 'rounded bg-yellow-400 px-4 py-2 font-semibold text-black disabled:opacity-40'
const vacio = { nombre: '', descripcion: '', categoria: '', costo: '', precio: '', umbral: '0', codigo: '', vencimiento: '' }

export default function ProductosPage() {
  const [busqueda, setBusqueda] = useState('')
  const [pagina, setPagina] = useState(1)
  const [datos, setDatos] = useState(null)
  const [categorias, setCategorias] = useState([])
  const [form, setForm] = useState(null)
  const [id, setId] = useState(null)
  const [nuevaCategoria, setNuevaCategoria] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    api(rutaCategorias, { signal: controller.signal }).then(setCategorias)
      .catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api(`${ruta}?q=${encodeURIComponent(busqueda)}&page=${pagina}`, { signal: controller.signal })
        .then(setDatos).catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    }, 200)
    return () => { clearTimeout(timer); controller.abort() }
  }, [busqueda, pagina, version])

  function abrir(producto) {
    setId(producto?.id ?? null)
    setForm(producto ? Object.fromEntries(Object.keys(vacio).map(k => [k, String(producto[k] ?? '')])) : vacio)
    setNuevaCategoria(''); setError(''); setMensaje('')
    window.scrollTo({ top: 0 })
  }

  const campo = nombre => ({ className: input, value: form[nombre], onChange: e => setForm({ ...form, [nombre]: e.target.value }) })

  async function crearCategoria() {
    const nombre = nuevaCategoria.trim()
    if (enviando || !nombre) return
    setEnviando(true); setError('')
    try {
      const categoria = await api(rutaCategorias, { method: 'POST', body: JSON.stringify({ nombre }) })
      setCategorias(actual => [...actual, categoria].sort((a, b) => a.nombre.localeCompare(b.nombre)))
      setForm(actual => ({ ...actual, categoria: String(categoria.id) }))
      setNuevaCategoria('')
    } catch (e) { setError(e.message) }
    finally { setEnviando(false) }
  }

  async function guardar(event) {
    event.preventDefault()
    if (enviando) return
    setEnviando(true); setError(''); setMensaje('')
    try {
      const producto = await api(id ? `${ruta}${id}/` : ruta, { method: id ? 'PUT' : 'POST',
        body: JSON.stringify({ ...form, categoria: Number(form.categoria), umbral: Number(form.umbral), vencimiento: form.vencimiento || null }) })
      setMensaje(id ? `Cambios guardados en ${producto.nombre}.`
        : `${producto.nombre} creado. Para venderlo, registra y recibe una compra: así ingresa el stock.`)
      setForm(null); setId(null); setVersion(v => v + 1)
    } catch (e) {
      setError(e.status ? e.message : 'No se pudo confirmar el guardado. Busca el producto en la lista antes de repetirlo.')
      if (!e.status) setVersion(v => v + 1)
    } finally { setEnviando(false) }
  }

  return <section className="space-y-4 text-gray-200">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-bold text-white">Productos</h1>
      {!form && <button className={boton} onClick={() => abrir(null)}>Nuevo producto</button>}
    </div>
    {error && <p role="alert" className="text-red-300">{error}</p>}
    {mensaje && <p role="status" className="text-green-300">{mensaje}</p>}

    {form && <form onSubmit={guardar} className="space-y-4 rounded bg-gray-800 p-4">
      <h2 className="text-xl font-bold text-white">{id ? 'Editar producto' : 'Nuevo producto'}</h2>
      <div className="grid gap-4 md:grid-cols-2">
        <label className="block">Nombre<input required maxLength="200" {...campo('nombre')} /></label>
        <label className="block">Código de barras (opcional)<input maxLength="100" {...campo('codigo')}
          onKeyDown={e => { if (e.key === 'Enter') e.preventDefault() }} /></label>
        <label className="block">Costo de compra<input type="number" required min="0" max="999999.99" step="0.01" {...campo('costo')} /></label>
        <label className="block">Precio de venta<input type="number" required min="0.01" max="999999.99" step="0.01" {...campo('precio')} /></label>
        <label className="block">Categoría<select required {...campo('categoria')}>
          <option value="">Seleccionar</option>
          {categorias.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
        </select></label>
        <div className="flex items-end gap-2">
          <label className="block grow">Agregar categoría<input className={input} maxLength="150" value={nuevaCategoria}
            onChange={e => setNuevaCategoria(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); crearCategoria() } }} /></label>
          <button type="button" className="whitespace-nowrap p-2 text-yellow-300 disabled:opacity-40" disabled={enviando || !nuevaCategoria.trim()}
            onClick={crearCategoria}>Crear categoría</button>
        </div>
        <label className="block">Avisar stock bajo desde<input type="number" required min="0" max="1000000" step="1" {...campo('umbral')} /></label>
        <label className="block">Vencimiento (opcional)<input type="date" {...campo('vencimiento')} /></label>
      </div>
      <label className="block">Descripción (opcional)<textarea rows="2" maxLength="500" {...campo('descripcion')} /></label>
      {Number(form.precio) > 0 && Number(form.precio) < Number(form.costo) &&
        <p className="text-yellow-300">El precio de venta es menor que el costo.</p>}
      <button className={boton} disabled={enviando}>{enviando ? 'Guardando…' : 'Guardar producto'}</button>
      <button type="button" className="ml-4" disabled={enviando} onClick={() => { setForm(null); setId(null); setError('') }}>Cancelar</button>
    </form>}

    <label className="block">Buscar por nombre o código<input className={input} value={busqueda}
      onChange={e => { setBusqueda(e.target.value); setPagina(1) }} /></label>
    <div className="overflow-x-auto"><table className="w-full text-left">
      <thead><tr className="border-b border-gray-600">
        <th className="py-2 pr-4">Producto</th><th className="pr-4">Categoría</th><th className="pr-4">Costo</th>
        <th className="pr-4">Precio</th><th className="pr-4">Stock</th><th />
      </tr></thead>
      <tbody>{datos?.results.map(p => <tr key={p.id} className="border-b border-gray-700">
        <td className="py-2 pr-4">{p.nombre}{p.codigo && <span className="block text-sm text-gray-400">{p.codigo}</span>}</td>
        <td className="pr-4">{p.categoria_nombre}</td><td className="pr-4">$ {p.costo}</td><td className="pr-4">$ {p.precio}</td>
        <td className="pr-4">{p.stock}{p.stock <= p.umbral && <span className="block text-sm text-yellow-300">{p.stock ? 'Stock bajo' : 'Sin stock'}</span>}</td>
        <td><button className="text-yellow-300 disabled:opacity-40" disabled={enviando} aria-label={`Editar ${p.nombre}`} onClick={() => abrir(p)}>Editar</button></td>
      </tr>)}</tbody>
    </table></div>
    {datos && !datos.results.length && <p>{busqueda ? 'Ningún producto coincide con la búsqueda.' : 'Todavía no hay productos.'}</p>}
    {(pagina > 1 || datos?.next) && <div className="flex items-center gap-4">
      <button disabled={pagina <= 1} onClick={() => setPagina(p => p - 1)} className="disabled:opacity-40">Anterior</button>
      <span>Página {pagina}</span>
      <button disabled={!datos?.next} onClick={() => setPagina(p => p + 1)} className="disabled:opacity-40">Siguiente</button>
    </div>}
  </section>
}
