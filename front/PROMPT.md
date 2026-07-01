# Frontend — tikitokens dashboard

Construye el frontend de un dashboard para tracking de costos de AI coding agents
(Claude Code, Gemini CLI). El backend ya existe y está completamente tipado.

## Stack

- **React 18** — hooks, functional components
- **Vite** — bundler y dev server
- **TypeScript** — tipado estricto
- **React Router v6** — navegación entre páginas
- **Tailwind CSS v3** — estilos utilitarios
- **Sin librerías de componentes UI** — componentes propios con Tailwind

## Sistema de diseño

Dark mode por defecto. Configurar en `tailwind.config.js` con colores custom:

```js
colors: {
  bg: {
    base:     '#0f1117',
    surface:  '#1a1d27',
    elevated: '#222535',
  },
  border:  '#2e3147',
  text: {
    primary:   '#e8eaf0',
    secondary: '#8b90a8',
    muted:     '#555a72',
  },
  accent:  '#6c8fff',
  'accent-hover': '#5a7aff',
  green:   '#4caf88',
  yellow:  '#f5c842',
  red:     '#e05c5c',
}
```

Todos los componentes usan estas clases Tailwind. Nunca valores de color hardcodeados inline.

## Backend

Base URL: `http://localhost:5000`
OpenAPI completo: `http://localhost:5000/openapi.json`

El schema completo de la API está embebido al final de este archivo.

### Evento SSE

`GET /api/events` — stream de eventos cuando cambian archivos de sesión.

```
data: {"provider_id": "claude", "project_id": "-home-..."}
```

Cuando llega un evento: refrescar summary y la lista de proyectos sin recargar la página.

### Notas sobre los datos

- `provider_id` puede ser `"claude"`, `"gemini"` o `"multiple"` (proyecto con ambos)
- `date` formato: `"2026-06-24T10:30"` (Claude) o `"2026-06-24 10:30"` (Gemini)
- `month` formato: `"2026-06"`
- Costos siempre en USD, vienen calculados del backend — no recalcular en frontend
- Tokens con separadores de miles: `1,234,567`
- Costos con 4 decimales: `$0.0023`

## Estructura de archivos

```
src/
  main.tsx
  App.tsx
  router.tsx           ← React Router v6
  api/
    client.ts          ← fetch wrapper con base URL y manejo de errores
    types.ts           ← tipos TypeScript generados del schema OpenAPI
  hooks/
    useSummary.ts
    useProjects.ts
    useProject.ts
    useModels.ts
    useSSE.ts          ← conexión SSE y re-fetch al recibir eventos
  pages/
    DashboardPage.tsx
    ProjectPage.tsx
    ModelsPage.tsx
  components/
    SummaryCards.tsx
    ProjectsTable.tsx
    ProjectHeader.tsx
    ModelBreakdown.tsx
    SessionsTable.tsx
    ProviderBadge.tsx  ← chip "Claude" | "Gemini" | "Multi"
    TokenBar.tsx       ← barra proporcional de tipos de token
    Pagination.tsx
    FilterBar.tsx      ← month dropdown + from/to date inputs
    LoadingSkeleton.tsx
    ErrorState.tsx
```

## Páginas

### `/` — Dashboard global

- **FilterBar** en la parte superior: selector de mes (dropdown con `available_months`)
  y opcionalmente `from_date`/`to_date`. Los filtros se persisten en la URL como query params.
- **SummaryCards**: 4 cards — Proyectos, Sesiones, Tokens totales, Costo total USD.
  Fuente: `GET /api/summary`.
- **Tabs de provider**: Todos | Claude | Gemini — filtra `provider_id` en la lista de proyectos.
- **ProjectsTable**: tabla paginada con sort.
  - Parámetros: `sort_by` (cost | sessions | last_active | tokens), `limit=20`, `offset`
  - Columnas: Proyecto, Provider (ProviderBadge), Sesiones, Input tokens, Output tokens,
    Cache tokens, Costo total
  - Click en fila → navega a `/projects/:id`
  - Paginación con Pagination component
- **Top 5 proyectos**: mini lista con barras de costo proporcional (de `top_projects` del summary)

### `/projects/:id` — Detalle de proyecto

- **ProjectHeader**: nombre, ProviderBadge, sesiones totales, costo total, último uso
- **FilterBar**: mes y rango de fechas — al cambiar, refrescar `by_model` y `sessions`
- **ModelBreakdown**: tabla de `by_model` — modelo, sesiones, mensajes, tokens, costo.
  Ordenado por costo DESC (ya viene así del backend).
- **TokenBar**: barra visual proporcional por tipo de token (input/output/cache/thoughts/tool)
- **SessionsTable**: tabla paginada de sesiones del proyecto.
  - Columnas: Fecha, Modelo, Mensajes (user + ai), Input, Output, Cache, Costo
  - Paginación usando `sessions_total`, `sessions_limit`, `sessions_offset`

### `/models` — Modelos

- Tabla de todos los modelos (fuente: `GET /api/models`).
  - Filtro por provider (tabs o dropdown)
  - Columnas: Modelo, Provider, Precio input/output/cache (USD/M tokens),
    Sesiones, Proyectos, Tokens consumidos, Costo total generado
  - Ordenado por costo total DESC (ya viene así del backend)

## Comportamiento general

- **Estados de carga**: skeleton placeholder mientras carga cada sección
- **Estados de error**: mensaje de error por sección, con botón de reintentar
- **Filtros en URL**: `?month=2026-06&provider_id=claude&from_date=2026-06-01` etc.
  Al recargar la página, los filtros se restauran.
- **SSE**: conectar al montar `App.tsx`. Al recibir un evento, llamar a `refresh()`
  en `useSummary` y `useProjects`.

## VISUALIZACIÓN DE TOKENS

Nunca sumes todos los tipos de tokens en una sola columna "Total" — tienen precios
distintos y el total sería engañoso.

### En tablas de lista (proyectos, sesiones, modelos)
Muestra tres columnas de tokens:
  - Input     → input_tokens
  - Output    → output_tokens
  - Cache     → cache_write_tokens + cache_read_tokens (sumados en una sola cifra)

### En detalles (sesión individual, proyecto con desglose por modelo)
Muestra el desglose completo, omitiendo las filas que sean 0:
  - Input tokens        (precio base)
  - Output tokens       (más caro)
  - Cache write tokens  (más caro que input — Claude solamente)
  - Cache read tokens   (muy barato — Claude y Gemini)
  - Thoughts tokens     (Gemini solamente)
  - Tool tokens         (Gemini solamente)

### Nunca mostrar un "Total tokens"
El total de tokens no tiene significado financiero porque mezcla tipos con precios
muy distintos (un cache read puede costar 10x menos que un input). El campo que
resume el uso es `total_cost`, no la suma de tokens.

### Qué muestra cada proveedor
  - claude-code: input, output, cache_write, cache_read (thoughts y tool siempre 0)
  - gemini-cli:  input, output, cache_read, thoughts, tool (cache_write siempre 0)
  - Agentes con modelos mixtos (ej: opencode): muestra todas las columnas que
    apliquen según los modelos que haya usado ese proyecto/sesión.

## Tipos TypeScript

Generar `src/api/types.ts` directamente del schema OpenAPI embebido abajo.
Los tipos principales son:

```typescript
// Resumen global
interface SummaryData {
  total: { projects: number; sessions: number; cost: number; tokens: TokenCounts }
  by_provider: Record<string, ProviderSummary>
  top_projects: TopProject[]
  available_months: string[]
  generated_at: string
}

interface TokenCounts {
  input: number; output: number; cache_write: number
  cache_read: number; thoughts: number; tool: number
}

// Proyecto en lista
interface ProjectOut {
  id: string; name: string; provider_id: string
  session_count: number; total_cost: number; last_active: string | null
  input_tokens: number; output_tokens: number; cache_write_tokens: number
  cache_read_tokens: number; thoughts_tokens: number; tool_tokens: number
}

// Detalle de proyecto
interface ProjectDetail extends ProjectOut {
  by_model: ModelStats[]
  sessions: SessionOut[]
  sessions_total: number; sessions_limit: number; sessions_offset: number
  available_months: string[]
}

interface ModelStats {
  model_id: string; provider_id: string
  sessions: number; messages: number; total_cost: number
  input_tokens: number; output_tokens: number; cache_write_tokens: number
  cache_read_tokens: number; thoughts_tokens: number; tool_tokens: number
}

interface SessionOut {
  uuid: string; date: string; month: string; model_id: string
  user_messages: number; ai_messages: number; total_cost: number
  input_tokens: number; output_tokens: number; cache_write_tokens: number
  cache_read_tokens: number; thoughts_tokens: number; tool_tokens: number
}

// Modelo con stats de uso
interface ModelOut {
  id: string; provider_id: string
  input_price: number; output_price: number; cache_write_price: number
  cache_read_price: number; thoughts_price: number; tool_price: number
  session_count: number; project_count: number; total_cost: number
  input_tokens: number; output_tokens: number; cache_write_tokens: number
  cache_read_tokens: number; thoughts_tokens: number; tool_tokens: number
}
```

---

## Schema OpenAPI completo

```json
{
  "openapi": "3.1.0",
  "info": {
    "title": "MicroCoreOS Gateway",
    "version": "0.1.0"
  },
  "paths": {
    "/api/events": {
      "get": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Sse Api Events",
        "operationId": "sse_api_events_api_events_get",
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {}
              }
            }
          }
        }
      }
    },
    "/api/models": {
      "get": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Get Api Models",
        "operationId": "get_api_models",
        "parameters": [
          {
            "name": "provider_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^(claude|gemini)$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Provider Id"
            }
          },
          {
            "name": "month",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Month"
            }
          },
          {
            "name": "from_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "From Date"
            }
          },
          {
            "name": "to_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "To Date"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ListModelsResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/parse/claude": {
      "post": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Post Api Parse Claude",
        "operationId": "post_api_parse_claude",
        "requestBody": {
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ParseClaudeRequest"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ParseClaudeResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/parse/gemini": {
      "post": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Post Api Parse Gemini",
        "operationId": "post_api_parse_gemini",
        "requestBody": {
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/ParseGeminiRequest"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ParseGeminiResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/projects": {
      "get": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Get Api Projects",
        "operationId": "get_api_projects",
        "parameters": [
          {
            "name": "provider_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "minLength": 1
                },
                {
                  "type": "null"
                }
              ],
              "title": "Provider Id"
            }
          },
          {
            "name": "month",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Month"
            }
          },
          {
            "name": "from_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "From Date"
            }
          },
          {
            "name": "to_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "To Date"
            }
          },
          {
            "name": "sort_by",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^(cost|messages|tokens|sessions|last_active)$"
                },
                {
                  "type": "null"
                }
              ],
              "default": "cost",
              "title": "Sort By"
            }
          },
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 500,
              "minimum": 1,
              "default": 50,
              "title": "Limit"
            }
          },
          {
            "name": "offset",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "minimum": 0,
              "default": 0,
              "title": "Offset"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ListProjectsResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/sessions": {
      "get": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Get Api Sessions",
        "operationId": "get_api_sessions",
        "parameters": [
          {
            "name": "provider_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "minLength": 1
                },
                {
                  "type": "null"
                }
              ],
              "title": "Provider Id"
            }
          },
          {
            "name": "project_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "minLength": 1
                },
                {
                  "type": "null"
                }
              ],
              "title": "Project Id"
            }
          },
          {
            "name": "month",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Month"
            }
          },
          {
            "name": "model_id",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "minLength": 1
                },
                {
                  "type": "null"
                }
              ],
              "title": "Model Id"
            }
          },
          {
            "name": "from_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "From Date"
            }
          },
          {
            "name": "to_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "To Date"
            }
          },
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 500,
              "minimum": 1,
              "default": 50,
              "title": "Limit"
            }
          },
          {
            "name": "offset",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "minimum": 0,
              "default": 0,
              "title": "Offset"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/ListSessionsResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/summary": {
      "get": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Get Api Summary",
        "operationId": "get_api_summary",
        "parameters": [
          {
            "name": "month",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Month"
            }
          },
          {
            "name": "from_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "From Date"
            }
          },
          {
            "name": "to_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "To Date"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/GetSummaryResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/models/{model_id}": {
      "put": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Put Api Models Model Id",
        "operationId": "put_api_models_model_id",
        "parameters": [
          {
            "name": "model_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Model Id"
            }
          }
        ],
        "requestBody": {
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/UpdateModelRequest"
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/UpdateModelResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/projects/{project_id}": {
      "get": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Get Api Projects Project Id",
        "operationId": "get_api_projects_project_id",
        "parameters": [
          {
            "name": "project_id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "minLength": 1,
              "title": "Project Id"
            }
          },
          {
            "name": "month",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "Month"
            }
          },
          {
            "name": "from_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "From Date"
            }
          },
          {
            "name": "to_date",
            "in": "query",
            "required": false,
            "schema": {
              "anyOf": [
                {
                  "type": "string",
                  "pattern": "^\\d{4}-\\d{2}-\\d{2}$"
                },
                {
                  "type": "null"
                }
              ],
              "title": "To Date"
            }
          },
          {
            "name": "limit",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "maximum": 500,
              "minimum": 1,
              "default": 50,
              "title": "Limit"
            }
          },
          {
            "name": "offset",
            "in": "query",
            "required": false,
            "schema": {
              "type": "integer",
              "minimum": 0,
              "default": 0,
              "title": "Offset"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/GetProjectResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    },
    "/api/sessions/{uuid}": {
      "get": {
        "tags": [
          "Dashboard"
        ],
        "summary": "Get Api Sessions Uuid",
        "operationId": "get_api_sessions_uuid",
        "parameters": [
          {
            "name": "uuid",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "title": "Uuid"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "Successful Response",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/GetSessionResponse"
                }
              }
            }
          },
          "422": {
            "description": "Validation Error",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/HTTPValidationError"
                }
              }
            }
          }
        }
      }
    }
  },
  "components": {
    "schemas": {
      "CreateUserRequest": {
        "properties": {
          "name": {
            "type": "string",
            "maxLength": 100,
            "minLength": 1,
            "title": "Name"
          },
          "email": {
            "type": "string",
            "format": "email",
            "title": "Email"
          },
          "password": {
            "type": "string",
            "minLength": 8,
            "title": "Password"
          }
        },
        "type": "object",
        "required": [
          "name",
          "email",
          "password"
        ],
        "title": "CreateUserRequest"
      },
      "CreateUserResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/CreatedUserData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "CreateUserResponse"
      },
      "CreatedUserData": {
        "properties": {
          "id": {
            "type": "integer",
            "title": "Id"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "email": {
            "type": "string",
            "format": "email",
            "title": "Email"
          },
          "roles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Roles"
          }
        },
        "type": "object",
        "required": [
          "id",
          "name",
          "email",
          "roles"
        ],
        "title": "CreatedUserData"
      },
      "DeleteUserResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "type": "null",
            "title": "Data"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "DeleteUserResponse"
      },
      "EventEntry": {
        "properties": {
          "event": {
            "type": "string",
            "title": "Event"
          },
          "subscribers": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Subscribers"
          },
          "last_emitters": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Last Emitters"
          },
          "times_fired": {
            "type": "integer",
            "title": "Times Fired"
          }
        },
        "type": "object",
        "required": [
          "event",
          "subscribers",
          "last_emitters",
          "times_fired"
        ],
        "title": "EventEntry"
      },
      "GetMeResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/mod_users_plugins_get_me_plugin_py__UserData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "GetMeResponse"
      },
      "GetProjectResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/ProjectDetail"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "GetProjectResponse"
      },
      "GetSessionResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/SessionDetail"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "GetSessionResponse"
      },
      "GetSummaryResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/SummaryData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "GetSummaryResponse"
      },
      "GetUserByIdResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/UserData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "GetUserByIdResponse"
      },
      "HTTPValidationError": {
        "properties": {
          "detail": {
            "items": {
              "$ref": "#/components/schemas/ValidationError"
            },
            "type": "array",
            "title": "Detail"
          }
        },
        "type": "object",
        "title": "HTTPValidationError"
      },
      "ListModelsData": {
        "properties": {
          "models": {
            "items": {
              "$ref": "#/components/schemas/mod_dashboard_plugins_list_models_plugin_py__ModelOut"
            },
            "type": "array",
            "title": "Models"
          }
        },
        "type": "object",
        "required": [
          "models"
        ],
        "title": "ListModelsData"
      },
      "ListModelsResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/ListModelsData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "ListModelsResponse"
      },
      "ListProjectsData": {
        "properties": {
          "projects": {
            "items": {
              "$ref": "#/components/schemas/ProjectOut"
            },
            "type": "array",
            "title": "Projects"
          },
          "total": {
            "type": "integer",
            "title": "Total"
          },
          "limit": {
            "type": "integer",
            "title": "Limit"
          },
          "offset": {
            "type": "integer",
            "title": "Offset"
          }
        },
        "type": "object",
        "required": [
          "projects",
          "total",
          "limit",
          "offset"
        ],
        "title": "ListProjectsData"
      },
      "ListProjectsResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/ListProjectsData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "ListProjectsResponse"
      },
      "ListSessionsData": {
        "properties": {
          "sessions": {
            "items": {
              "$ref": "#/components/schemas/SessionListItem"
            },
            "type": "array",
            "title": "Sessions"
          },
          "total": {
            "type": "integer",
            "title": "Total"
          },
          "limit": {
            "type": "integer",
            "title": "Limit"
          },
          "offset": {
            "type": "integer",
            "title": "Offset"
          }
        },
        "type": "object",
        "required": [
          "sessions",
          "total",
          "limit",
          "offset"
        ],
        "title": "ListSessionsData"
      },
      "ListSessionsResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/ListSessionsData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "ListSessionsResponse"
      },
      "ListUsersData": {
        "properties": {
          "users": {
            "items": {
              "$ref": "#/components/schemas/mod_users_plugins_get_users_plugin_py__UserData"
            },
            "type": "array",
            "title": "Users"
          },
          "limit": {
            "type": "integer",
            "title": "Limit"
          },
          "offset": {
            "type": "integer",
            "title": "Offset"
          }
        },
        "type": "object",
        "required": [
          "users",
          "limit",
          "offset"
        ],
        "title": "ListUsersData"
      },
      "ListUsersResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/ListUsersData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "ListUsersResponse"
      },
      "LoginData": {
        "properties": {
          "token": {
            "type": "string",
            "title": "Token"
          }
        },
        "type": "object",
        "required": [
          "token"
        ],
        "title": "LoginData"
      },
      "LoginRequest": {
        "properties": {
          "email": {
            "type": "string",
            "format": "email",
            "title": "Email"
          },
          "password": {
            "type": "string",
            "minLength": 1,
            "title": "Password"
          }
        },
        "type": "object",
        "required": [
          "email",
          "password"
        ],
        "title": "LoginRequest"
      },
      "LoginResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/LoginData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "LoginResponse"
      },
      "LogoutResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "type": "null",
            "title": "Data"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "LogoutResponse"
      },
      "MetricRecord": {
        "properties": {
          "tool": {
            "type": "string",
            "title": "Tool"
          },
          "method": {
            "type": "string",
            "title": "Method"
          },
          "duration_ms": {
            "type": "number",
            "title": "Duration Ms"
          },
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "timestamp": {
            "type": "number",
            "title": "Timestamp"
          }
        },
        "type": "object",
        "required": [
          "tool",
          "method",
          "duration_ms",
          "success",
          "timestamp"
        ],
        "title": "MetricRecord"
      },
      "ModelOut": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "provider_id": {
            "type": "string",
            "title": "Provider Id"
          },
          "input_price": {
            "type": "number",
            "title": "Input Price"
          },
          "output_price": {
            "type": "number",
            "title": "Output Price"
          },
          "cache_write_price": {
            "type": "number",
            "title": "Cache Write Price"
          },
          "cache_read_price": {
            "type": "number",
            "title": "Cache Read Price"
          },
          "thoughts_price": {
            "type": "number",
            "title": "Thoughts Price"
          },
          "tool_price": {
            "type": "number",
            "title": "Tool Price"
          }
        },
        "type": "object",
        "required": [
          "id",
          "provider_id",
          "input_price",
          "output_price",
          "cache_write_price",
          "cache_read_price",
          "thoughts_price",
          "tool_price"
        ],
        "title": "ModelOut"
      },
      "ModelStats": {
        "properties": {
          "model_id": {
            "type": "string",
            "title": "Model Id"
          },
          "provider_id": {
            "type": "string",
            "title": "Provider Id"
          },
          "sessions": {
            "type": "integer",
            "title": "Sessions"
          },
          "messages": {
            "type": "integer",
            "title": "Messages"
          },
          "input_tokens": {
            "type": "integer",
            "title": "Input Tokens"
          },
          "output_tokens": {
            "type": "integer",
            "title": "Output Tokens"
          },
          "cache_write_tokens": {
            "type": "integer",
            "title": "Cache Write Tokens"
          },
          "cache_read_tokens": {
            "type": "integer",
            "title": "Cache Read Tokens"
          },
          "thoughts_tokens": {
            "type": "integer",
            "title": "Thoughts Tokens"
          },
          "tool_tokens": {
            "type": "integer",
            "title": "Tool Tokens"
          },
          "total_cost": {
            "type": "number",
            "title": "Total Cost"
          }
        },
        "type": "object",
        "required": [
          "model_id",
          "provider_id",
          "sessions",
          "messages",
          "input_tokens",
          "output_tokens",
          "cache_write_tokens",
          "cache_read_tokens",
          "thoughts_tokens",
          "tool_tokens",
          "total_cost"
        ],
        "title": "ModelStats"
      },
      "ParseClaudeRequest": {
        "properties": {},
        "type": "object",
        "title": "ParseClaudeRequest"
      },
      "ParseClaudeResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "title": "Data"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "ParseClaudeResponse"
      },
      "ParseGeminiRequest": {
        "properties": {},
        "type": "object",
        "title": "ParseGeminiRequest"
      },
      "ParseGeminiResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "title": "Data"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "ParseGeminiResponse"
      },
      "PingData": {
        "properties": {
          "status": {
            "type": "string",
            "title": "Status"
          },
          "message": {
            "type": "string",
            "title": "Message"
          }
        },
        "type": "object",
        "required": [
          "status",
          "message"
        ],
        "title": "PingData"
      },
      "PingResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/PingData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "PingResponse"
      },
      "PluginStatus": {
        "properties": {
          "name": {
            "type": "string",
            "title": "Name"
          },
          "domain": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Domain"
          },
          "status": {
            "type": "string",
            "title": "Status"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          },
          "tools": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Tools",
            "default": []
          }
        },
        "type": "object",
        "required": [
          "name",
          "status"
        ],
        "title": "PluginStatus"
      },
      "ProjectDetail": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "provider_id": {
            "type": "string",
            "title": "Provider Id"
          },
          "session_count": {
            "type": "integer",
            "title": "Session Count"
          },
          "total_cost": {
            "type": "number",
            "title": "Total Cost"
          },
          "last_active": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Last Active"
          },
          "input_tokens": {
            "type": "integer",
            "title": "Input Tokens"
          },
          "output_tokens": {
            "type": "integer",
            "title": "Output Tokens"
          },
          "cache_write_tokens": {
            "type": "integer",
            "title": "Cache Write Tokens"
          },
          "cache_read_tokens": {
            "type": "integer",
            "title": "Cache Read Tokens"
          },
          "thoughts_tokens": {
            "type": "integer",
            "title": "Thoughts Tokens"
          },
          "tool_tokens": {
            "type": "integer",
            "title": "Tool Tokens"
          },
          "by_model": {
            "items": {
              "$ref": "#/components/schemas/ModelStats"
            },
            "type": "array",
            "title": "By Model"
          },
          "sessions": {
            "items": {
              "$ref": "#/components/schemas/SessionOut"
            },
            "type": "array",
            "title": "Sessions"
          },
          "sessions_total": {
            "type": "integer",
            "title": "Sessions Total"
          },
          "sessions_limit": {
            "type": "integer",
            "title": "Sessions Limit"
          },
          "sessions_offset": {
            "type": "integer",
            "title": "Sessions Offset"
          },
          "available_months": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Available Months"
          }
        },
        "type": "object",
        "required": [
          "id",
          "name",
          "provider_id",
          "session_count",
          "total_cost",
          "last_active",
          "input_tokens",
          "output_tokens",
          "cache_write_tokens",
          "cache_read_tokens",
          "thoughts_tokens",
          "tool_tokens",
          "by_model",
          "sessions",
          "sessions_total",
          "sessions_limit",
          "sessions_offset",
          "available_months"
        ],
        "title": "ProjectDetail"
      },
      "ProjectOut": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "provider_id": {
            "type": "string",
            "title": "Provider Id"
          },
          "session_count": {
            "type": "integer",
            "title": "Session Count"
          },
          "total_cost": {
            "type": "number",
            "title": "Total Cost"
          },
          "last_active": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Last Active"
          },
          "input_tokens": {
            "type": "integer",
            "title": "Input Tokens"
          },
          "output_tokens": {
            "type": "integer",
            "title": "Output Tokens"
          },
          "cache_write_tokens": {
            "type": "integer",
            "title": "Cache Write Tokens"
          },
          "cache_read_tokens": {
            "type": "integer",
            "title": "Cache Read Tokens"
          },
          "thoughts_tokens": {
            "type": "integer",
            "title": "Thoughts Tokens"
          },
          "tool_tokens": {
            "type": "integer",
            "title": "Tool Tokens"
          }
        },
        "type": "object",
        "required": [
          "id",
          "name",
          "provider_id",
          "session_count",
          "total_cost",
          "last_active",
          "input_tokens",
          "output_tokens",
          "cache_write_tokens",
          "cache_read_tokens",
          "thoughts_tokens",
          "tool_tokens"
        ],
        "title": "ProjectOut"
      },
      "ProviderSummary": {
        "properties": {
          "projects": {
            "type": "integer",
            "title": "Projects"
          },
          "sessions": {
            "type": "integer",
            "title": "Sessions"
          },
          "cost": {
            "type": "number",
            "title": "Cost"
          },
          "tokens": {
            "$ref": "#/components/schemas/TokenCounts"
          }
        },
        "type": "object",
        "required": [
          "projects",
          "sessions",
          "cost",
          "tokens"
        ],
        "title": "ProviderSummary"
      },
      "SessionDetail": {
        "properties": {
          "uuid": {
            "type": "string",
            "title": "Uuid"
          },
          "project_id": {
            "type": "string",
            "title": "Project Id"
          },
          "project_name": {
            "type": "string",
            "title": "Project Name"
          },
          "provider_id": {
            "type": "string",
            "title": "Provider Id"
          },
          "model_id": {
            "type": "string",
            "title": "Model Id"
          },
          "date": {
            "type": "string",
            "title": "Date"
          },
          "month": {
            "type": "string",
            "title": "Month"
          },
          "user_messages": {
            "type": "integer",
            "title": "User Messages"
          },
          "ai_messages": {
            "type": "integer",
            "title": "Ai Messages"
          },
          "input_tokens": {
            "type": "integer",
            "title": "Input Tokens"
          },
          "output_tokens": {
            "type": "integer",
            "title": "Output Tokens"
          },
          "cache_write_tokens": {
            "type": "integer",
            "title": "Cache Write Tokens"
          },
          "cache_read_tokens": {
            "type": "integer",
            "title": "Cache Read Tokens"
          },
          "thoughts_tokens": {
            "type": "integer",
            "title": "Thoughts Tokens"
          },
          "tool_tokens": {
            "type": "integer",
            "title": "Tool Tokens"
          },
          "total_cost": {
            "type": "number",
            "title": "Total Cost"
          },
          "parsed_at": {
            "type": "string",
            "title": "Parsed At"
          }
        },
        "type": "object",
        "required": [
          "uuid",
          "project_id",
          "project_name",
          "provider_id",
          "model_id",
          "date",
          "month",
          "user_messages",
          "ai_messages",
          "input_tokens",
          "output_tokens",
          "cache_write_tokens",
          "cache_read_tokens",
          "thoughts_tokens",
          "tool_tokens",
          "total_cost",
          "parsed_at"
        ],
        "title": "SessionDetail"
      },
      "SessionListItem": {
        "properties": {
          "uuid": {
            "type": "string",
            "title": "Uuid"
          },
          "project_id": {
            "type": "string",
            "title": "Project Id"
          },
          "project_name": {
            "type": "string",
            "title": "Project Name"
          },
          "provider_id": {
            "type": "string",
            "title": "Provider Id"
          },
          "model_id": {
            "type": "string",
            "title": "Model Id"
          },
          "date": {
            "type": "string",
            "title": "Date"
          },
          "month": {
            "type": "string",
            "title": "Month"
          },
          "user_messages": {
            "type": "integer",
            "title": "User Messages"
          },
          "ai_messages": {
            "type": "integer",
            "title": "Ai Messages"
          },
          "input_tokens": {
            "type": "integer",
            "title": "Input Tokens"
          },
          "output_tokens": {
            "type": "integer",
            "title": "Output Tokens"
          },
          "cache_write_tokens": {
            "type": "integer",
            "title": "Cache Write Tokens"
          },
          "cache_read_tokens": {
            "type": "integer",
            "title": "Cache Read Tokens"
          },
          "thoughts_tokens": {
            "type": "integer",
            "title": "Thoughts Tokens"
          },
          "tool_tokens": {
            "type": "integer",
            "title": "Tool Tokens"
          },
          "total_cost": {
            "type": "number",
            "title": "Total Cost"
          }
        },
        "type": "object",
        "required": [
          "uuid",
          "project_id",
          "project_name",
          "provider_id",
          "model_id",
          "date",
          "month",
          "user_messages",
          "ai_messages",
          "input_tokens",
          "output_tokens",
          "cache_write_tokens",
          "cache_read_tokens",
          "thoughts_tokens",
          "tool_tokens",
          "total_cost"
        ],
        "title": "SessionListItem"
      },
      "SessionOut": {
        "properties": {
          "uuid": {
            "type": "string",
            "title": "Uuid"
          },
          "date": {
            "type": "string",
            "title": "Date"
          },
          "month": {
            "type": "string",
            "title": "Month"
          },
          "model_id": {
            "type": "string",
            "title": "Model Id"
          },
          "user_messages": {
            "type": "integer",
            "title": "User Messages"
          },
          "ai_messages": {
            "type": "integer",
            "title": "Ai Messages"
          },
          "input_tokens": {
            "type": "integer",
            "title": "Input Tokens"
          },
          "output_tokens": {
            "type": "integer",
            "title": "Output Tokens"
          },
          "cache_write_tokens": {
            "type": "integer",
            "title": "Cache Write Tokens"
          },
          "cache_read_tokens": {
            "type": "integer",
            "title": "Cache Read Tokens"
          },
          "thoughts_tokens": {
            "type": "integer",
            "title": "Thoughts Tokens"
          },
          "tool_tokens": {
            "type": "integer",
            "title": "Tool Tokens"
          },
          "total_cost": {
            "type": "number",
            "title": "Total Cost"
          }
        },
        "type": "object",
        "required": [
          "uuid",
          "date",
          "month",
          "model_id",
          "user_messages",
          "ai_messages",
          "input_tokens",
          "output_tokens",
          "cache_write_tokens",
          "cache_read_tokens",
          "thoughts_tokens",
          "tool_tokens",
          "total_cost"
        ],
        "title": "SessionOut"
      },
      "SummaryData": {
        "properties": {
          "total": {
            "$ref": "#/components/schemas/TotalSummary"
          },
          "by_provider": {
            "additionalProperties": {
              "$ref": "#/components/schemas/ProviderSummary"
            },
            "type": "object",
            "title": "By Provider"
          },
          "top_projects": {
            "items": {
              "$ref": "#/components/schemas/TopProject"
            },
            "type": "array",
            "title": "Top Projects"
          },
          "available_months": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Available Months"
          },
          "generated_at": {
            "type": "string",
            "title": "Generated At"
          }
        },
        "type": "object",
        "required": [
          "total",
          "by_provider",
          "top_projects",
          "available_months",
          "generated_at"
        ],
        "title": "SummaryData"
      },
      "SystemEventsData": {
        "properties": {
          "events": {
            "items": {
              "$ref": "#/components/schemas/EventEntry"
            },
            "type": "array",
            "title": "Events"
          }
        },
        "type": "object",
        "required": [
          "events"
        ],
        "title": "SystemEventsData"
      },
      "SystemEventsResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/SystemEventsData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "SystemEventsResponse"
      },
      "SystemMetricsResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "items": {
                  "$ref": "#/components/schemas/MetricRecord"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "title": "Data"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "SystemMetricsResponse"
      },
      "SystemStatusData": {
        "properties": {
          "tools": {
            "items": {
              "$ref": "#/components/schemas/ToolStatus"
            },
            "type": "array",
            "title": "Tools"
          },
          "plugins": {
            "items": {
              "$ref": "#/components/schemas/PluginStatus"
            },
            "type": "array",
            "title": "Plugins"
          }
        },
        "type": "object",
        "required": [
          "tools",
          "plugins"
        ],
        "title": "SystemStatusData"
      },
      "SystemStatusResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/SystemStatusData"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "SystemStatusResponse"
      },
      "SystemTracesFlatResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "items": {
                  "$ref": "#/components/schemas/TraceFlatNode"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "title": "Data"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "SystemTracesFlatResponse"
      },
      "SystemTracesTreeResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "items": {
                  "$ref": "#/components/schemas/TraceNode"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "title": "Data"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "SystemTracesTreeResponse"
      },
      "TokenCounts": {
        "properties": {
          "input": {
            "type": "integer",
            "title": "Input"
          },
          "output": {
            "type": "integer",
            "title": "Output"
          },
          "cache_write": {
            "type": "integer",
            "title": "Cache Write"
          },
          "cache_read": {
            "type": "integer",
            "title": "Cache Read"
          },
          "thoughts": {
            "type": "integer",
            "title": "Thoughts"
          },
          "tool": {
            "type": "integer",
            "title": "Tool"
          }
        },
        "type": "object",
        "required": [
          "input",
          "output",
          "cache_write",
          "cache_read",
          "thoughts",
          "tool"
        ],
        "title": "TokenCounts"
      },
      "ToolStatus": {
        "properties": {
          "name": {
            "type": "string",
            "title": "Name"
          },
          "status": {
            "type": "string",
            "title": "Status"
          },
          "message": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Message"
          }
        },
        "type": "object",
        "required": [
          "name",
          "status"
        ],
        "title": "ToolStatus"
      },
      "TopProject": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "provider_id": {
            "type": "string",
            "title": "Provider Id"
          },
          "cost": {
            "type": "number",
            "title": "Cost"
          }
        },
        "type": "object",
        "required": [
          "id",
          "name",
          "provider_id",
          "cost"
        ],
        "title": "TopProject"
      },
      "TotalSummary": {
        "properties": {
          "projects": {
            "type": "integer",
            "title": "Projects"
          },
          "sessions": {
            "type": "integer",
            "title": "Sessions"
          },
          "cost": {
            "type": "number",
            "title": "Cost"
          },
          "tokens": {
            "$ref": "#/components/schemas/TokenCounts"
          }
        },
        "type": "object",
        "required": [
          "projects",
          "sessions",
          "cost",
          "tokens"
        ],
        "title": "TotalSummary"
      },
      "TraceFlatNode": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "parent_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Parent Id"
          },
          "event": {
            "type": "string",
            "title": "Event"
          },
          "emitter": {
            "type": "string",
            "title": "Emitter"
          },
          "subscribers": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Subscribers"
          },
          "payload_keys": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Payload Keys"
          },
          "timestamp": {
            "type": "number",
            "title": "Timestamp"
          },
          "key": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Key"
          },
          "priority": {
            "anyOf": [
              {
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "title": "Priority"
          },
          "delay": {
            "anyOf": [
              {
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "title": "Delay"
          }
        },
        "type": "object",
        "required": [
          "id",
          "event",
          "emitter",
          "subscribers",
          "payload_keys",
          "timestamp"
        ],
        "title": "TraceFlatNode"
      },
      "TraceNode": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "parent_id": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Parent Id"
          },
          "event": {
            "type": "string",
            "title": "Event"
          },
          "emitter": {
            "type": "string",
            "title": "Emitter"
          },
          "subscribers": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Subscribers"
          },
          "payload_keys": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Payload Keys"
          },
          "timestamp": {
            "type": "number",
            "title": "Timestamp"
          },
          "key": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Key"
          },
          "priority": {
            "anyOf": [
              {
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "title": "Priority"
          },
          "delay": {
            "anyOf": [
              {
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "title": "Delay"
          },
          "children": {
            "items": {
              "$ref": "#/components/schemas/TraceNode"
            },
            "type": "array",
            "title": "Children",
            "default": []
          }
        },
        "type": "object",
        "required": [
          "id",
          "event",
          "emitter",
          "subscribers",
          "payload_keys",
          "timestamp"
        ],
        "title": "TraceNode"
      },
      "UpdateModelRequest": {
        "properties": {
          "model_id": {
            "type": "string",
            "minLength": 1,
            "title": "Model Id"
          },
          "input_price": {
            "type": "number",
            "minimum": 0.0,
            "title": "Input Price"
          },
          "output_price": {
            "type": "number",
            "minimum": 0.0,
            "title": "Output Price"
          },
          "cache_write_price": {
            "type": "number",
            "minimum": 0.0,
            "title": "Cache Write Price"
          },
          "cache_read_price": {
            "type": "number",
            "minimum": 0.0,
            "title": "Cache Read Price"
          },
          "thoughts_price": {
            "type": "number",
            "minimum": 0.0,
            "title": "Thoughts Price"
          },
          "tool_price": {
            "type": "number",
            "minimum": 0.0,
            "title": "Tool Price"
          }
        },
        "type": "object",
        "required": [
          "model_id",
          "input_price",
          "output_price",
          "cache_write_price",
          "cache_read_price",
          "thoughts_price",
          "tool_price"
        ],
        "title": "UpdateModelRequest"
      },
      "UpdateModelResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "anyOf": [
              {
                "$ref": "#/components/schemas/ModelOut"
              },
              {
                "type": "null"
              }
            ]
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "UpdateModelResponse"
      },
      "UpdateUserRequest": {
        "properties": {
          "name": {
            "anyOf": [
              {
                "type": "string",
                "maxLength": 100,
                "minLength": 1
              },
              {
                "type": "null"
              }
            ],
            "title": "Name"
          },
          "email": {
            "anyOf": [
              {
                "type": "string",
                "format": "email"
              },
              {
                "type": "null"
              }
            ],
            "title": "Email"
          },
          "password": {
            "anyOf": [
              {
                "type": "string",
                "minLength": 8
              },
              {
                "type": "null"
              }
            ],
            "title": "Password"
          }
        },
        "type": "object",
        "title": "UpdateUserRequest"
      },
      "UpdateUserResponse": {
        "properties": {
          "success": {
            "type": "boolean",
            "title": "Success"
          },
          "data": {
            "type": "null",
            "title": "Data"
          },
          "error": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "title": "Error"
          }
        },
        "type": "object",
        "required": [
          "success"
        ],
        "title": "UpdateUserResponse"
      },
      "UserData": {
        "properties": {
          "id": {
            "type": "integer",
            "title": "Id"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "email": {
            "type": "string",
            "format": "email",
            "title": "Email"
          }
        },
        "type": "object",
        "required": [
          "id",
          "name",
          "email"
        ],
        "title": "UserData"
      },
      "ValidationError": {
        "properties": {
          "loc": {
            "items": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "integer"
                }
              ]
            },
            "type": "array",
            "title": "Location"
          },
          "msg": {
            "type": "string",
            "title": "Message"
          },
          "type": {
            "type": "string",
            "title": "Error Type"
          }
        },
        "type": "object",
        "required": [
          "loc",
          "msg",
          "type"
        ],
        "title": "ValidationError"
      },
      "mod_dashboard_plugins_list_models_plugin_py__ModelOut": {
        "properties": {
          "id": {
            "type": "string",
            "title": "Id"
          },
          "provider_id": {
            "type": "string",
            "title": "Provider Id"
          },
          "input_price": {
            "type": "number",
            "title": "Input Price"
          },
          "output_price": {
            "type": "number",
            "title": "Output Price"
          },
          "cache_write_price": {
            "type": "number",
            "title": "Cache Write Price"
          },
          "cache_read_price": {
            "type": "number",
            "title": "Cache Read Price"
          },
          "thoughts_price": {
            "type": "number",
            "title": "Thoughts Price"
          },
          "tool_price": {
            "type": "number",
            "title": "Tool Price"
          },
          "session_count": {
            "type": "integer",
            "title": "Session Count"
          },
          "project_count": {
            "type": "integer",
            "title": "Project Count"
          },
          "total_cost": {
            "type": "number",
            "title": "Total Cost"
          },
          "input_tokens": {
            "type": "integer",
            "title": "Input Tokens"
          },
          "output_tokens": {
            "type": "integer",
            "title": "Output Tokens"
          },
          "cache_write_tokens": {
            "type": "integer",
            "title": "Cache Write Tokens"
          },
          "cache_read_tokens": {
            "type": "integer",
            "title": "Cache Read Tokens"
          },
          "thoughts_tokens": {
            "type": "integer",
            "title": "Thoughts Tokens"
          },
          "tool_tokens": {
            "type": "integer",
            "title": "Tool Tokens"
          }
        },
        "type": "object",
        "required": [
          "id",
          "provider_id",
          "input_price",
          "output_price",
          "cache_write_price",
          "cache_read_price",
          "thoughts_price",
          "tool_price",
          "session_count",
          "project_count",
          "total_cost",
          "input_tokens",
          "output_tokens",
          "cache_write_tokens",
          "cache_read_tokens",
          "thoughts_tokens",
          "tool_tokens"
        ],
        "title": "ModelOut"
      },
      "mod_users_plugins_get_me_plugin_py__UserData": {
        "properties": {
          "id": {
            "type": "integer",
            "title": "Id"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "email": {
            "type": "string",
            "format": "email",
            "title": "Email"
          },
          "roles": {
            "items": {
              "type": "string"
            },
            "type": "array",
            "title": "Roles"
          }
        },
        "type": "object",
        "required": [
          "id",
          "name",
          "email",
          "roles"
        ],
        "title": "UserData"
      },
      "mod_users_plugins_get_users_plugin_py__UserData": {
        "properties": {
          "id": {
            "type": "integer",
            "title": "Id"
          },
          "name": {
            "type": "string",
            "title": "Name"
          },
          "email": {
            "type": "string",
            "format": "email",
            "title": "Email"
          }
        },
        "type": "object",
        "required": [
          "id",
          "name",
          "email"
        ],
        "title": "UserData"
      }
    }
  }
}

```
