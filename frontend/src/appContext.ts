import { useOutletContext } from 'react-router'

/** What App shares with the pages drawn inside it. */
export type AppContext = {
  /** True while the Profile screen has an edit or import in progress that is not saved yet. */
  profileEditing: boolean
  /** Fetch the saved profile again, after something other than the Profile screen changed it. */
  reloadProfile: () => void
}

export const useAppContext = () => useOutletContext<AppContext>()