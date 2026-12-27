// Extends app.json. Development builds may talk plain HTTP to the dev server and the
// coach server on your Wi-Fi. Production builds allow HTTPS only (no arbitrary loads),
// which real health data requires.
module.exports = ({ config }) => {
  if (process.env.EAS_BUILD_PROFILE !== 'production') return config;
  return {
    ...config,
    ios: {
      ...config.ios,
      infoPlist: {
        ...config.ios.infoPlist,
        NSAppTransportSecurity: { NSAllowsArbitraryLoads: false },
      },
    },
  };
};
