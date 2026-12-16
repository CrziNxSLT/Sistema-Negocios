import { test, expect } from '@playwright/test'

for (const [role, destination] of [
  ['jefe', '/jefe/home'],
  ['empleado', '/empleado/home'],
  ['cliente', '/cliente/home'],
]) {
  test(`inicia sesión como ${role}`, async ({ page }) => {
    await page.goto('/')
    await page.getByLabel('Nombre de usuario').fill(`e2e_${role}`)
    await page.getByLabel('Contraseña').fill('e2e-test-password')
    await page.getByRole('button', { name: 'Ingresar' }).click()
    await expect(page).toHaveURL(new RegExp(`${destination}$`))
  })
}

test('rechaza credenciales incorrectas', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Nombre de usuario').fill('e2e_jefe')
  await page.getByLabel('Contraseña').fill('incorrecta')
  await page.getByRole('button', { name: 'Ingresar' }).click()
  await expect(page.getByText('Nombre de usuario o contraseña incorrectos.')).toBeVisible()
})

test('protege las rutas sin sesión', async ({ page }) => {
  await page.goto('/jefe/home')
  await expect(page).toHaveURL(/\/$/)
})
