const variant = process.env.EXPO_PUBLIC_APP_VARIANT || 'all';
const suffix = variant === 'all' ? 'demo' : variant;
const labels = { all: 'Demo', customer: 'Farmer', owner: 'Owner', admin: 'Admin' };
module.exports = {
  expo: {
    name: `YantraSaathi ${labels[variant] || 'Demo'}`,
    slug: `yantrasaathi-${suffix}`,
    version: '0.1.0',
    orientation: 'portrait',
    userInterfaceStyle: 'light',
    icon: './assets/icon.png',
    splash: { image: './assets/splash.png', resizeMode: 'contain', backgroundColor: '#f3f7f1' },
    ios: {
      supportsTablet: true,
      bundleIdentifier: `org.silverrupee.yantrasaathi.${suffix}`
    },
    android: {
      package: `org.silverrupee.yantrasaathi.${suffix}`,
      adaptiveIcon: { foregroundImage: './assets/adaptive-icon.png', backgroundColor: '#f3f7f1' },
      permissions: ['ACCESS_COARSE_LOCATION', 'ACCESS_FINE_LOCATION']
    },
    plugins: [
      ['expo-location', { locationWhenInUsePermission: 'Use location to find nearby farm machine listings. You can enter coordinates instead.' }],
      'expo-secure-store'
    ],
    extra: { appVariant: variant, demoOnly: true,
      ...(process.env.EXPO_PUBLIC_EAS_PROJECT_ID ? { eas: { projectId: process.env.EXPO_PUBLIC_EAS_PROJECT_ID } } : {})
    }
  }
};
