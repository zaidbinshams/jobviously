import { Navigate, type RouteObject } from 'react-router'
import App from './App.tsx'
import JobAnalysisPage from './components/JobAnalysisPage.tsx'
import JobsList from './components/JobsList.tsx'
import PrivacyPage from './components/PrivacyPage.tsx'
import TailoredPage from './components/TailoredPage.tsx'
import { EditJobPage, NewJobPage } from './components/JobPages.tsx'

/**
 * Every page address in the app. The profile page is drawn by App itself (it stays mounted so unsaved
 * edits survive a visit to another page), so its route renders nothing extra.
 */
export const routes: RouteObject[] = [
  {
    path: '/',
    element: <App />,
    children: [
      { index: true, element: <Navigate to="/profile" replace /> },
      { path: 'profile', element: null },
      { path: 'jobs', element: <JobsList /> },
      { path: 'jobs/new', element: <NewJobPage /> },
      { path: 'jobs/:jobId', element: <JobAnalysisPage /> },
      { path: 'jobs/:jobId/edit', element: <EditJobPage /> },
      { path: 'jobs/:jobId/tailored', element: <TailoredPage /> },
      { path: 'privacy', element: <PrivacyPage /> },
      { path: '*', element: <Navigate to="/profile" replace /> },
    ],
  },
]