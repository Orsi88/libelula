// API client: keeps the tokens, renews the 30-minute access token with the refresh token once, then retries.
const ACCESS = 'libelula.access'
const REFRESH = 'libelula.refresh'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export function saveSession(access: string, refresh: string) {
  localStorage.setItem(ACCESS, access)
  localStorage.setItem(REFRESH, refresh)
}

export async function logout() {
  const refresh = localStorage.getItem(REFRESH)
  localStorage.removeItem(ACCESS)
  localStorage.removeItem(REFRESH)
  if (refresh) await fetch('/api/auth/logout', json('POST', { refresh_token: refresh })).catch(() => undefined)
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

async function renew(): Promise<boolean> {
  const refresh = localStorage.getItem(REFRESH)
  if (!refresh) return false
  const res = await fetch('/api/auth/refresh', json('POST', { refresh_token: refresh }))
  if (!res.ok) return false
  localStorage.setItem(ACCESS, ((await res.json()) as { access_token: string }).access_token)
  return true
}

async function message(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown }
    return typeof body.detail === 'string' ? body.detail : 'Dados inválidos.'
  } catch {
    return `Erro ${res.status}`
  }
}

export async function request(path: string, init: RequestInit = {}, canRenew = true): Promise<Response> {
  const headers = new Headers(init.headers)
  const access = localStorage.getItem(ACCESS)
  if (access) headers.set('Authorization', `Bearer ${access}`)
  const res = await fetch(`/api${path}`, { ...init, headers })
  if (res.status === 401 && canRenew && (await renew())) return request(path, init, false)
  if (!res.ok) throw new ApiError(res.status, await message(res))
  return res
}

export async function get<T>(path: string): Promise<T> {
  return (await request(path)).json() as Promise<T>
}

export async function post<T>(path: string, body: unknown, canRenew = true): Promise<T> {
  return send<T>('POST', path, body, canRenew)
}

export async function send<T>(method: string, path: string, body?: unknown, canRenew = true): Promise<T> {
  const res = await request(path, body === undefined ? { method } : json(method, body), canRenew)
  return (res.status === 204 ? undefined : await res.json()) as T
}

// Shapes returned by the API
export type Me = { id: string; email: string; name: string; is_admin: boolean; must_change_password: boolean }
export type Project = {
  id: string; name: string; status: string; timezone: string; role: string | null
  organization_id: string; organization_name: string
  can_upload: boolean; can_review: boolean; can_manage: boolean
}
export type UserRow = {
  id: string; email: string; name: string; is_admin: boolean; status: string
  must_change_password: boolean; organizations: string[]; temporary_password: string | null
}
export type Org = { id: string; name: string; status: string; members: number; projects: number }
export type OrgMember = { user_id: string; name: string; email: string; status: string; since: string }
export type TeamMember = { user_id: string; name: string; email: string; role: string; since: string }
export type UserOption = { id: string; name: string; email: string }

export const ROLE_LABEL: Record<string, string> = { RESPONSAVEL: 'Responsável', VISUALIZADOR: 'Visualizador' }
export const PROJECT_STATUS: Record<string, string> = {
  ACTIVE: 'Ativo', ARCHIVED: 'Arquivado', COMPLETED: 'Concluído', CANCELLED: 'Cancelado',
}
export type UploadResult = {
  filename: string | null; status: 'accepted' | 'duplicate' | 'rejected'
  image_id: string | null; reason: string | null; analysis_queued: boolean
}
export type OccurrenceItem = {
  id: string; image_id: string; status: string; created_at: string; captured_at: string | null
  original_filename: string | null; confidence: string | null; reviews: number
}
export type Analysis = {
  id: string; model: string; status: string; requested_at: string; predicted_label: string | null
  confidence: string | null; threshold: string; is_possible_anomaly: boolean | null
}
export type Review = {
  sequence: number; decision: string; justification: string | null; reviewed_by: string; reviewed_at: string
}
export type OccurrenceDetail = {
  id: string; project_id: string; image_id: string; status: string; created_at: string
  captured_at: string | null; received_at: string; latitude: string | null; longitude: string | null
  original_filename: string | null; image_available: boolean; can_review: boolean
  analyses: Analysis[]; reviews: Review[]
}

export type ImageItem = {
  id: string; original_filename: string | null; origin: 'AUTOMATIC_DEVICE' | 'APP_CAPTURE' | 'UPLOAD'
  captured_at: string | null; received_at: string; processing_status: string; storage_status: string
  sha256: string; size_bytes: number; occurrence_id: string | null; occurrence_status: string | null
  analysis: { status: string; confidence: string | null; is_possible_anomaly: boolean | null; model: string } | null
}
export type ImageAnalysis = {
  id: string; status: string; model: string; threshold: string; requested_at: string; finished_at: string | null
  predicted_label: string | null; confidence: string | null; is_possible_anomaly: boolean | null; error_message: string | null
}
export type ImageDetail = ImageItem & {
  project_id: string; mime_type: string; processed_at: string | null
  latitude: string | null; longitude: string | null; location_accuracy_m: string | null
  exif_metadata: Record<string, unknown> | null; sent_by: string | null; analyses: ImageAnalysis[]
  active_model: string | null; active_threshold: string | null
}

export type Allocation = {
  id: string; project_id: string; project_name: string; allocated_at: string; allocated_by: string
  deallocated_at: string | null; deallocated_by: string | null; end_reason: string | null
}
export type Device = {
  id: string; organization_id: string; organization_name: string; code: string; name: string | null
  type: 'HELMET_CAMERA' | 'MOBILE_TEST'; registration_status: string; operational_status: string
  last_seen_at: string | null; credential_active: boolean; credential_issued_at: string | null; created_at: string
  allocation: Allocation | null
}
export type DeviceDetail = Device & { history: Allocation[] }
export type DeviceCreated = { device: Device; credential: string }
export type CollectionVersion = {
  id: string; days_of_week: number[]; window_start: string; window_end: string; interval_seconds: number
  valid_from: string; valid_to: string | null; created_by: string
}
export type Collection = { timezone: string; can_edit: boolean; current: CollectionVersion | null; versions: CollectionVersion[] }
