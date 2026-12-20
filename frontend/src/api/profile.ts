import { ApiError, apiRequest } from './client.ts'
import type { Profile } from './types.ts'

/** This browser's saved profile, or null if none has been saved yet. */
export async function getProfile(signal?: AbortSignal): Promise<Profile | null> {
  try {
    return await apiRequest<Profile>('/api/profile', { signal })
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}

/** Save (create or replace) the profile. Returns it as stored, with ids filled in. */
export function saveProfile(profile: Profile): Promise<Profile> {
  return apiRequest<Profile>('/api/profile', {
    method: 'PUT',
    body: JSON.stringify(profile),
  })
}