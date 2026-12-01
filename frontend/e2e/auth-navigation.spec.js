import {test, expect} from '@playwright/test';

test('unauthenticated users see login and registration navigation', async ({page}) => {
  await page.goto('/login');
  await expect(page.getByRole('heading', {name: 'Welcome back'})).toBeVisible();
  await page.getByRole('link', {name: 'Register'}).click();
  await expect(page.getByRole('heading', {name: 'Create your account'})).toBeVisible();
});

test('protected routes redirect to login', async ({page}) => {
  await page.goto('/history');
  await expect(page).toHaveURL(/\/login$/);
});

test('user completes register, login, dashboard, and logout flow', async ({page}) => {
  const email = `e2e-${Date.now()}@example.com`;
  await page.goto('/register');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', {exact: true}).fill('a secure e2e password');
  await page.getByLabel('Confirm password').fill('a secure e2e password');
  await page.getByRole('button', {name: 'Register'}).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', {exact: true}).fill('a secure e2e password');
  await page.getByRole('button', {name: 'Log in'}).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole('heading', {name: 'Make your next move with clarity.'})).toBeVisible();
  await page.getByRole('button', {name: 'Log out'}).click();
  await expect(page).toHaveURL(/\/login$/);
});
