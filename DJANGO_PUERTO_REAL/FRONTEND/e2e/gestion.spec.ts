import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

async function entrarComoJefe(page: Page) {
  await page.goto('/')
  await page.getByLabel('Nombre de usuario').fill('e2e_jefe')
  await page.getByLabel('Contraseña').fill('e2e-test-password')
  await page.getByRole('button', { name: 'Ingresar' }).click()
  await expect(page).toHaveURL(/\/jefe\/home$/)
}

test('crea y recibe una compra y consulta el reporte', async ({ page }) => {
  await entrarComoJefe(page)
  await page.getByRole('link', { name: 'Compras y proveedores' }).click()
  await page.getByRole('combobox', { name: 'Proveedor', exact: true }).selectOption({ label: 'Proveedor E2E' })
  await page.getByLabel('Buscar producto').fill('Producto E2E')
  await page.getByRole('button', { name: 'Agregar', exact: true }).click()
  await page.getByRole('button', { name: 'Crear compra' }).click()
  await expect(page.getByRole('status')).toHaveText('Compra creada.')
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Recibir mercadería' }).first().click()
  await expect(page.getByRole('status')).toHaveText('Recepción registrada.')
  await page.getByRole('link', { name: 'Reportes de Venta' }).click()
  await page.getByRole('button', { name: 'Consultar' }).click()
  await expect(page.getByRole('heading', { name: 'Compras recibidas' })).toBeVisible()
})

test('registra y busca un cliente', async ({ page }) => {
  await entrarComoJefe(page)
  await page.getByRole('link', { name: 'Clientes', exact: true }).click()
  const usuario = `cliente_${Date.now()}`
  await page.getByLabel('Usuario', { exact: true }).fill(usuario)
  await page.getByLabel('Clave inicial').fill('ClaveSegura!83725')
  await page.getByLabel('Nombre', { exact: true }).fill('Ana')
  await page.getByRole('button', { name: 'Guardar cliente' }).click()
  await expect(page.getByRole('status')).toHaveText('Cliente guardado.')
  await page.getByLabel('Buscar por nombre, usuario o DNI').fill(usuario)
  await expect(page.getByText(new RegExp(usuario))).toBeVisible()
})
