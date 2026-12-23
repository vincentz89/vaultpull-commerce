import type { MetadataRoute } from "next";

// Expose Web App Manifest metadata to enable Add-to-Home-Screen PWA installation
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "VaultPull PH — Collectibles Storefront",
    short_name: "VaultPull",
    description: "Mobile-first PH collectibles PWA backed by decoupled FastAPI and ERP sync.",
    start_url: "/",
    display: "standalone",
    background_color: "#F6F7FB",
    theme_color: "#292C6A",
  };
}