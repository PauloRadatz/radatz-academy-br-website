// Radatz Academy BR — Design System v1.0 (Obsidian / Steel / Crimson)
// Tailwind CDN configuration for the interactive visual reference in docs/design-system/.
window.tailwind = window.tailwind || {};
window.tailwind.config = {
  theme: {
    extend: {
      colors: {
        obsidian: {
          950: '#0A0A0B',
          900: '#141416',
          850: '#1C1C20',
          800: '#242429',
        },
        steel: {
          50: '#FAFAFB',
          100: '#F1F1F2',
          200: '#E6E6E8',
          300: '#D4D4D8',
          400: '#A1A1AA',
          500: '#71717A',
          600: '#52525B',
          700: '#3F3F46',
          800: '#27272A',
          900: '#18181B',
          950: '#111113',
        },
        crimson: {
          50: '#FEF2F2',
          100: '#FEE2E2',
          200: '#FECACA',
          400: '#F87171',
          500: '#EF4444',
          600: '#DC2626',
          700: '#B91C1C',
          800: '#991B1B',
          900: '#7F1D1D',
        },
        'ra-base': '#F1F1F2',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        display: ['Space Grotesk', 'Inter', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Consolas', 'monospace'],
      },
      letterSpacing: {
        'super-wide': '0.18em',
      },
      animation: {
        'spin-slow': 'spin 6s linear infinite',
        'shimmer': 'shimmer 1.8s infinite',
        'float': 'float 8s ease-in-out infinite',
        'pulse-dot': 'pulseDot 2.2s ease-in-out infinite',
      },
      keyframes: {
        shimmer: {
          from: { transform: 'translateX(-100%) skewX(-15deg)' },
          to: { transform: 'translateX(200%) skewX(-15deg)' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-10px)' },
        },
        pulseDot: {
          '0%, 100%': { opacity: '1', transform: 'scale(1)' },
          '50%': { opacity: '0.45', transform: 'scale(0.85)' },
        },
      },
    },
  },
  plugins: [
    function ({ addUtilities }) {
      const rotateUtilities = {};
      const rotateValues = [0, 5, 8, 10, 12, 15, 20, 30, 45];
      rotateValues.forEach((value) => {
        rotateUtilities[`.rotate-x-${value}`] = { transform: `rotateX(${value}deg)` };
        rotateUtilities[`.-rotate-x-${value}`] = { transform: `rotateX(-${value}deg)` };
        rotateUtilities[`.rotate-y-${value}`] = { transform: `rotateY(${value}deg)` };
        rotateUtilities[`.-rotate-y-${value}`] = { transform: `rotateY(-${value}deg)` };
      });
      addUtilities({
        ...rotateUtilities,
        '.perspective-1000': { perspective: '1000px' },
        '.preserve-3d': { 'transform-style': 'preserve-3d' },
        '.backface-hidden': { 'backface-visibility': 'hidden' },
        '.-translate-z-10': { transform: 'translateZ(-2.5rem)' },
      });
    },
  ],
};
