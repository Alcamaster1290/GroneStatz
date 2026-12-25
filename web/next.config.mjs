/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // "standalone" solo para la imagen de Docker (NEXT_OUTPUT=standalone); `next start` local no lo admite.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  poweredByHeader: false,
  // Liga 2 y Liga 3 viven en `app/competicion/[liga]`; la URL pública es /liga-2/... y /liga-3/... (los `Link` usan siempre la pública).
  async rewrites() {
    return [{ source: "/liga-:n(2|3)/:path*", destination: "/competicion/liga-:n/:path*" }];
  },
};

export default nextConfig;
