import { NextRequest, NextResponse } from 'next/server'

// Docker internal DNS when running in container; localhost:8000 for local dev
const BACKEND = process.env.BACKEND_INTERNAL_URL
  || (process.env.NODE_ENV === 'production' ? 'http://backend:8000' : 'http://localhost:8000')

// In Docker dev mode the Next.js server is inside the frontend container.
// "localhost:8000" from inside that container would hit itself, not the backend.
// Force Docker-internal hostname when the BACKEND_INTERNAL_URL is not set.
const IS_DOCKER = !!(process.env.POSTGRES_URL || process.env.REDIS_URL)
const BACKEND_URL = IS_DOCKER ? 'http://backend:8000' : 'http://localhost:8000'

export async function POST(req: NextRequest) {
  try {
    const body = await req.text()
    const upstream = await fetch(`${BACKEND_URL}/api/forecast`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      // No timeout needed — Next.js route inherits Vercel/Node.js defaults
    })
    const data = await upstream.json()
    return NextResponse.json(data, { status: upstream.status })
  } catch (err) {
    return NextResponse.json(
      { detail: `Forecast proxy error: ${(err as Error).message}` },
      { status: 502 }
    )
  }
}
