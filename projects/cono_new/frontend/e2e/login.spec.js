import { expect, test } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await page.route('**/api/**', route => {
    if (route.request().url().includes('/auth/captcha/')) {
      return route.fulfill({ json: { key: 'e2e-captcha', image: '' } })
    }
    return route.fulfill({ json: {} })
  })
})

test('login page renders the form and validates empty submit', async ({ page }) => {
  await page.goto('/login')

  await expect(page.getByRole('heading', { name: '系统登录' })).toBeVisible()
  await expect(page.getByPlaceholder('用户名')).toBeVisible()
  await expect(page.getByPlaceholder('密码')).toBeVisible()

  await page.getByRole('button', { name: /登\s*录/ }).click()
  await expect(page.getByText('请输入用户名和密码')).toBeVisible()
})

test('login page keeps the form usable on a phone viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/login')

  await expect(page.getByRole('heading', { name: '系统登录' })).toBeVisible()
  await expect(page.getByPlaceholder('用户名')).toBeInViewport()
  await expect(page.getByRole('button', { name: /登\s*录/ })).toBeInViewport()
})
