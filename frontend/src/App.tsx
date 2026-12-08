import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth/AuthContext'
import { AuthProvider } from './auth/AuthProvider'
import AppShell from './layout/AppShell'
import Backlog from './pages/Backlog'
import ComingSoon from './pages/ComingSoon'
import Dashboard from './pages/Dashboard'
import Login from './pages/Login'
import MyRequests from './pages/MyRequests'
import Notifications from './pages/Notifications'
import Prioritization from './pages/Prioritization'
import RequestDetail from './pages/RequestDetail'
import RequestsList from './pages/RequestsList'
import Roadmap from './pages/Roadmap'
import Status from './pages/Status'
import StoryGenerator from './pages/StoryGenerator'
import SubmitRequest from './pages/SubmitRequest'
import Traceability from './pages/Traceability'
import UserStories from './pages/UserStories'

const PLANNED: [string, string][] = []

function Screens() {
  const { user } = useAuth()
  if (!user) return <Login />
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/requests" element={<RequestsList />} />
        <Route path="/requests/new" element={<SubmitRequest />} />
        <Route path="/requests/:id" element={<RequestDetail />} />
        <Route path="/my-requests" element={<MyRequests />} />
        <Route path="/prioritization" element={<Prioritization />} />
        <Route path="/notifications" element={<Notifications />} />
        <Route path="/user-stories" element={<UserStories />} />
        <Route path="/user-stories/:id" element={<StoryGenerator />} />
        <Route path="/traceability" element={<Traceability />} />
        <Route path="/roadmap" element={<Roadmap />} />
        <Route path="/backlog" element={<Backlog />} />
        <Route path="/dashboard" element={<Dashboard />} />
        {PLANNED.map(([path, title]) => (
          <Route key={path} path={`/${path}`} element={<ComingSoon title={title} />} />
        ))}
        <Route path="*" element={<Navigate to="/requests" replace />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/status" element={<Status />} />
        <Route
          path="*"
          element={
            <AuthProvider>
              <Screens />
            </AuthProvider>
          }
        />
      </Routes>
    </BrowserRouter>
  )
}
