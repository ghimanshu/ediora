# Developer Agent Instructions

## Project Context & Structure
- **Tech Stack:** Next.js 16/React 19/TypeScript frontend, Next.js internal API proxy, FastAPI/Python 3.12+ backend, PostgreSQL 16, and Docker Compose deployment
- **Directory Layout:**
  - Frontend: `/src`
  - Internal API: `/src/app/api`
  - Backend: `../edora-backend`

## Architecture & API Flow
- **Strict API Routing:** The frontend must **always** call the internal API first.
- **Internal Proxy Pattern:** The internal API must handle forwarding requests to the backend API.
- **No Direct Backend Calls:** Never call the backend API directly from the frontend under any circumstances.
- **Frontend Alignment:** Ensure all frontend logic, state management, and integration patterns remain strictly aligned with the internal API flow.

## Code Quality & Verification
- Follow established coding best practices, including clean architecture, proper error handling, strict type safety, and modular design.
- **Verification:** You may run `[e.g., npm run lint / npm run build]` to verify syntax, but **do not** run frontend or backend unit tests unless explicitly asked.

## Response Formatting Rules
- **Backend Changes Last:** Always place any backend-related changes or instructions at the very end of your response (right before the sign-off). This includes:
  - API endpoint or contract changes
  - New database table generation
  - Table schema or structure modifications
  - Any other backend-related implementation updates
