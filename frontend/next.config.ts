import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Genera un servidor autocontenido para una imagen Docker ligera.
  output: "standalone",
};

export default nextConfig;
