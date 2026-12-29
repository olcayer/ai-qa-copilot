export default {
  ...(process.env.DOCKER_STANDALONE === "1" ? { output: "standalone" } : {}),
  turbopack: { root: import.meta.dirname },
  outputFileTracingRoot: import.meta.dirname,
  async rewrites() {
    return [{ source: "/api/:path*", destination: (process.env.API_ORIGIN || "http://127.0.0.1:8000") + "/api/:path*" }];
  },
};
