import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { operacionesApi } from '../operacionesApi'

const panel = '/api/caja/panel/'

export default function CajaPage() {
  const [caja, setCaja] = useState(null)
  const [monto, setMonto] = useState('')
  const [observaciones, setObservaciones] = useState('')
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    operacionesApi(panel, { signal: controller.signal }).then(setCaja)
      .catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    return () => controller.abort()
  }, [version])

  async function guardar(event) {
    event.preventDefault()
    if (!caja || enviando) return
    const cerrar = Boolean(caja.caja)
    if (!window.confirm(`¿${cerrar ? 'Cerrar' : 'Abrir'} la caja con $${monto}?`)) return
    setEnviando(true); setError(''); setMensaje('')
    const data = cerrar ? { accion: 'cerrar', caja: caja.caja, monto_cierre_real: monto, observaciones_cierre: observaciones }
      : { accion: 'abrir', monto_inicial: monto, desc_ajuste: observaciones }
    try {
      const resultado = await operacionesApi(panel, { method: 'POST', body: JSON.stringify(data) })
      setMensaje(cerrar ? `Caja cerrada. Diferencia: $${resultado.diferencia}.` : 'Caja abierta.')
      setMonto(''); setObservaciones('')
    } catch (e) {
      setError(e.status ? e.message : 'No se pudo confirmar la operación. Revisa el estado de caja antes de repetirla.')
    } finally { setCaja(null); setEnviando(false); setVersion(v => v + 1) }
  }

  return <section className="max-w-xl space-y-4 text-gray-200">
    <h1 className="text-2xl font-bold text-white">Control de caja</h1>
    {error && <p role="alert" className="text-red-300">{error}</p>}
    {mensaje && <p role="status" className="text-green-300">{mensaje}</p>}
    {!caja && <button className="text-yellow-300" onClick={() => { setError(''); setVersion(v => v + 1) }}>Actualizar estado</button>}
    {caja && <>
      <p>{caja.caja ? `Caja #${caja.caja} abierta · Saldo teórico $${caja.teorico}` : 'No tienes una caja abierta.'}</p>
      <form onSubmit={guardar} className="space-y-3 rounded bg-gray-800 p-4">
        <label className="block">{caja.caja ? 'Monto contado al cierre' : 'Monto inicial'}
          <input type="number" min="0" max="99999999.99" step="0.01" required value={monto}
            onChange={e => setMonto(e.target.value)} className="block w-full rounded bg-gray-900 p-2" />
        </label>
        <label className="block">Observaciones
          <input maxLength="200" value={observaciones} onChange={e => setObservaciones(e.target.value)}
            className="block w-full rounded bg-gray-900 p-2" />
        </label>
        <button disabled={enviando} className="rounded bg-yellow-400 px-4 py-2 text-black">{caja.caja ? 'Cerrar caja' : 'Abrir caja'}</button>
      </form>
      {caja.caja && <Link className="text-yellow-300" to="../pos">Ir al punto de venta</Link>}
    </>}
  </section>
}
