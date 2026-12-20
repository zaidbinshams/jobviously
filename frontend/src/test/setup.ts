import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// Tear down rendered components and fake browser functions after every test.
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})