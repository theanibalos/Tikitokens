import { createBrowserRouter } from 'react-router-dom'
import { App } from './App'
import { DashboardPage } from './pages/DashboardPage'
import { ProjectsPage } from './pages/ProjectsPage'
import { ProjectPage } from './pages/ProjectPage'
import { SessionsPage } from './pages/SessionsPage'
import { SessionPage } from './pages/SessionPage'
import { ModelsPage } from './pages/ModelsPage'

export const router = createBrowserRouter([
  {
    path: '/',
    element: <App />,
    children: [
      { index: true,              element: <DashboardPage /> },
      { path: 'projects',         element: <ProjectsPage /> },
      { path: 'projects/detail',   element: <ProjectPage /> },
      { path: 'sessions',         element: <SessionsPage /> },
      { path: 'sessions/detail', element: <SessionPage /> },
      { path: 'models',           element: <ModelsPage /> },
    ],
  },
])
