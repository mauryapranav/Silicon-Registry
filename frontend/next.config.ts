import type {NextConfig} from 'next';

const config: NextConfig = {
  skipTrailingSlashRedirect: true,
  async redirects() {
    return [
      {source: '/machines', destination: '/?kind=machine', permanent: true},
      {source: '/machines/pk/:id', destination: '/hardware/machine/:id', permanent: true},
      {source: '/components/pk/:id', destination: '/hardware/component/:id', permanent: true},
      {source: '/reports/submit', destination: '/contribute', permanent: true},
    ];
  },
};
export default config;
