import {NextResponse, type NextRequest} from 'next/server';

export function proxy(request: NextRequest) {
  const backend = new URL(process.env.BACKEND_URL || 'http://127.0.0.1:8000');
  backend.pathname = request.nextUrl.pathname;
  backend.search = request.nextUrl.search;
  return NextResponse.rewrite(backend);
}

export const config = {
  matcher: ['/api/:path*', '/_allauth/:path*', '/accounts/:path*', '/admin/:path*',
    '/attachments/:path*', '/health/:path*', '/static/:path*'],
};
