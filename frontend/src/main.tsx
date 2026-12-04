import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes, useParams } from 'react-router'
import Layout from './Layout'
import ChangePassword from './pages/ChangePassword'
import Login from './pages/Login'
import DeviceNew from './pages/admin/DeviceNew'
import DeviceMode from './pages/DeviceMode'
import DevicePage from './pages/admin/DevicePage'
import Devices from './pages/admin/Devices'
import OrganizationPage from './pages/admin/OrganizationPage'
import CollectionPage from './pages/CollectionPage'
import ProjectDevices from './pages/ProjectDevices'
import Organizations from './pages/admin/Organizations'
import Users from './pages/admin/Users'
import OccurrencePage from './pages/OccurrencePage'
import ImagePage from './pages/ImagePage'
import ImagesPage from './pages/ImagesPage'
import Occurrences from './pages/Occurrences'
import Overview from './pages/Overview'
import ProjectStatus from './pages/ProjectStatus'
import Projects from './pages/Projects'
import Team from './pages/Team'
import Upload from './pages/Upload'
import { RequireAdmin, RequireSession, SessionProvider } from './session'
import './styles.css'

const ToOverview = () => <Navigate to={`/projetos/${useParams().projectId}/visao-geral`} replace />

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <SessionProvider>
        <Routes>
          <Route path="/entrar" element={<Login />} />
          <Route path="/dispositivo" element={<DeviceMode />} />
          <Route path="/trocar-senha" element={<RequireSession><ChangePassword /></RequireSession>} />
          <Route element={<RequireSession><Layout /></RequireSession>}>
            <Route path="/" element={<Projects />} />
            <Route path="/projetos/:projectId" element={<ToOverview />} />
            <Route path="/projetos/:projectId/visao-geral" element={<Overview />} />
            <Route path="/projetos/:projectId/imagens" element={<ImagesPage />} />
            <Route path="/projetos/:projectId/imagens/:imageId" element={<ImagePage />} />
            <Route path="/projetos/:projectId/ocorrencias" element={<Occurrences />} />
            <Route path="/projetos/:projectId/ocorrencias/:occurrenceId" element={<OccurrencePage />} />
            <Route path="/projetos/:projectId/enviar" element={<Upload />} />
            <Route path="/projetos/:projectId/dispositivos" element={<ProjectDevices />} />
            <Route path="/projetos/:projectId/coleta" element={<CollectionPage />} />
            <Route path="/projetos/:projectId/equipe" element={<Team />} />
            <Route path="/projetos/:projectId/situacao" element={<ProjectStatus />} />
            <Route element={<RequireAdmin />}>
              <Route path="/admin/usuarios" element={<Users />} />
              <Route path="/admin/dispositivos" element={<Devices />} />
              <Route path="/admin/dispositivos/novo" element={<DeviceNew />} />
              <Route path="/admin/dispositivos/:deviceId" element={<DevicePage />} />
              <Route path="/admin/organizacoes" element={<Organizations />} />
              <Route path="/admin/organizacoes/:orgId" element={<OrganizationPage />} />
            </Route>
          </Route>
        </Routes>
      </SessionProvider>
    </BrowserRouter>
  </StrictMode>,
)
