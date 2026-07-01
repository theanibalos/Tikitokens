export interface TokenCounts {
  input: number
  output: number
  cache_write: number
  cache_read: number
  thoughts: number
  tool: number
}

export interface TotalSummary {
  projects: number
  sessions: number
  cost: number
  tokens: TokenCounts
}

export interface AgentSummary {
  projects: number
  sessions: number
  cost: number
  tokens: TokenCounts
}

export interface TopProject {
  id: number
  name: string
  agent_id: string
  cost: number
}

export interface SummaryData {
  total: TotalSummary
  by_agent: Record<string, AgentSummary>
  top_projects: TopProject[]
  available_months: string[]
  generated_at: string
}

export interface ProjectOut {
  id: number
  name: string
  agent_id: string
  session_count: number
  total_cost: number
  last_active: string | null
  input_tokens: number
  output_tokens: number
  cache_write_tokens: number
  cache_read_tokens: number
  thoughts_tokens: number
  tool_tokens: number
}

export interface ModelStats {
  model_id: string
  agent_id: string
  sessions: number
  messages: number
  total_cost: number
  input_tokens: number
  output_tokens: number
  cache_write_tokens: number
  cache_read_tokens: number
  thoughts_tokens: number
  tool_tokens: number
}

export interface SessionOut {
  uuid: string
  date: string
  month: string
  model_id: string
  user_messages: number
  ai_messages: number
  total_cost: number
  input_tokens: number
  output_tokens: number
  cache_write_tokens: number
  cache_read_tokens: number
  thoughts_tokens: number
  tool_tokens: number
}

export interface ProjectDetail extends ProjectOut {
  by_model: ModelStats[]
  sessions: SessionOut[]
  sessions_total: number
  sessions_limit: number
  sessions_offset: number
  available_months: string[]
}

export interface ModelOut {
  id: string
  provider_id: string
  input_price: number
  output_price: number
  cache_write_price: number
  cache_read_price: number
  thoughts_price: number
  tool_price: number
  session_count: number
  project_count: number
  total_cost: number
  input_tokens: number
  output_tokens: number
  cache_write_tokens: number
  cache_read_tokens: number
  thoughts_tokens: number
  tool_tokens: number
}

export interface ListProjectsData {
  projects: ProjectOut[]
  total: number
  limit: number
  offset: number
}

export interface ListModelsData {
  models: ModelOut[]
}

export interface SessionDetail {
  uuid: string
  project_id: string
  project_name: string
  agent_id: string
  model_id: string
  date: string
  month: string
  user_messages: number
  ai_messages: number
  input_tokens: number
  output_tokens: number
  cache_write_tokens: number
  cache_read_tokens: number
  thoughts_tokens: number
  tool_tokens: number
  total_cost: number
  parsed_at: string
}

export interface ApiResponse<T> {
  success: boolean
  data: T | null
  error: string | null
}

export interface ProjectFilters {
  month?: string
  from_date?: string
  to_date?: string
  agent_id?: string
  sort_by?: string
  limit?: number
  offset?: number
}

export interface SummaryFilters {
  month?: string
  from_date?: string
  to_date?: string
}

export interface ProjectDetailFilters {
  month?: string
  from_date?: string
  to_date?: string
  limit?: number
  offset?: number
}

export interface ModelFilters {
  provider_id?: string
  month?: string
  from_date?: string
  to_date?: string
}
