/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        cmrl: {
          DEFAULT: "#0a558c",
          dark: "#063a63",
          light: "#3287c0",
          accent: "#f3a712",
        },
      },
    },
  },
  plugins: [],
};
