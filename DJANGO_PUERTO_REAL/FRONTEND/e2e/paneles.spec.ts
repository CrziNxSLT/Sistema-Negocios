import { test, expect } from '@playwright/test'

test('consulta inventario y caja desde el menú operativo', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Nombre de usuario').fill('e2e_empleado')
  await page.getByLabel('Contraseña').fill('e2e-test-password')
  await page.getByRole('button', { name: 'Ingresar' }).click()
  await expect(page).toHaveURL(/\/empleado\/home$/)
  await page.getByRole('link', { name: 'Stock', exact: true }).click()
  await page.getByLabel('Buscar producto o código').fill('Producto E2E')
  await expect(page.getByRole('cell', { name: 'Producto E2E' })).toBeVisible()
  await page.getByRole('link', { name: 'Control de Caja' }).click()
  await expect(page.getByRole('heading', { name: 'Control de caja' })).toBeVisible()
  await expect(page.getByText(/Caja #\d+ abierta/)).toBeVisible()
})
