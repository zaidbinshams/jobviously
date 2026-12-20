import { describe, expect, it } from 'vitest'
import openapi from '../../../docs/openapi.json'
import { SCHEMA_FIELDS } from './types.ts'

type SchemaMap = Record<string, { properties?: Record<string, unknown> }>
const schemas = openapi.components.schemas as unknown as SchemaMap

describe('API types match docs/openapi.json', () => {
  for (const [name, fields] of Object.entries(SCHEMA_FIELDS)) {
    it(`${name} has the same fields as the backend`, () => {
      const backendFields = Object.keys(schemas[name]?.properties ?? {}).sort()
      expect(Object.keys(fields).sort()).toEqual(backendFields)
    })
  }
})