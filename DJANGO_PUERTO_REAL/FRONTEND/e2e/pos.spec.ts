import { test, expect } from '@playwright/test'

test('registra una venta en efectivo y muestra el vuelto', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Nombre de usuario').fill('e2e_empleado')
  await page.getByLabel('Contraseña').fill('e2e-test-password')
  await page.getByRole('button', { name: 'Ingresar' }).click()
  await expect(page).toHaveURL(/\/empleado\/home$/)
  await page.goto('/empleado/pos')
  await expect(page.getByText(/Caja #/)).toBeVisible()
  await page.getByLabel('Buscar producto').fill('Producto E2E')
  await page.getByRole('button', { name: 'Agregar', exact: true }).click()
  await page.getByLabel('Buscar cliente').fill('e2e_cliente')
  await page.getByRole('button', { name: 'e2e_cliente', exact: true }).click()
  await page.getByLabel('Efectivo recibido').fill('20.00')
  await page.getByRole('button', { name: 'Revisar cobro' }).click()
  await expect(page.getByRole('dialog')).toContainText('Vuelto $ 5.00')
  await page.getByRole('button', { name: 'Confirmar venta' }).click()
  await expect(page.getByRole('status')).toContainText('registrada. Vuelto $ 5.00')
})

