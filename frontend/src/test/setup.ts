import '@testing-library/jest-dom/vitest'
// A pretend IndexedDB, so the code that keeps the browser's saved copy can run in tests.
import 'fake-indexeddb/auto'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// Tear down rendered components and fake browser functions after every test.
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})