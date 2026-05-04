/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  transpilePackages: ['@copilotkit/react-core', '@copilotkit/react-ui', '@copilotkit/runtime'],
  webpack(config) {
    // Silence katex CSS imports that come from CopilotKit's markdown renderer
    config.module.rules.push({
      test: /katex\/dist\/katex\.min\.css$/,
      use: 'null-loader',
    });
    return config;
  },
};

module.exports = nextConfig;
