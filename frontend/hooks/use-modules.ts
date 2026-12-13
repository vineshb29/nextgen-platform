import { useUser } from "@clerk/nextjs";
import { useMemo } from "react";
import { MODULE_REGISTRY, ModuleDefinition } from "@/app/dashboard/module-registry";

export function useModules() {
  const { user, isLoaded } = useUser();

  const visibleSet = useMemo(() => {
    // 1. Determine the raw access string/array
    let mode: string | string[] = process.env.NEXT_PUBLIC_PRODUCT_MODE ?? "all";
    
    // Override with user's specific access if defined in Clerk
    const userAccess = user?.publicMetadata?.productAccess;
    if (userAccess) {
      mode = userAccess as string | string[];
    }

    // 2. Normalize to a comma-separated string for uniform processing
    const modeString = Array.isArray(mode) ? mode.join(",") : String(mode);
    
    if (modeString === "all" || modeString === "") {
      return new Set(MODULE_REGISTRY.map((m) => m.id));
    }

    const tokens = modeString.split(",").map((t) => t.trim().toLowerCase());
    const visible = new Set<string>();

    for (const token of tokens) {
      if (token === "tax-velocity" || token === "client-intelligence" || token === "shared") {
        for (const mod of MODULE_REGISTRY) {
          if (mod.family === token) visible.add(mod.id);
        }
        // Implicitly include shared modules when granting a whole family
        if (token !== "shared") {
          for (const mod of MODULE_REGISTRY) {
            if (mod.family === "shared") visible.add(mod.id);
          }
        }
      } else {
        // Treat token as an individual module ID
        const found = MODULE_REGISTRY.find((m) => m.id === token);
        if (found) visible.add(found.id);
      }
    }

    return visible;
  }, [user?.publicMetadata?.productAccess]);

  const isModuleVisible = (moduleId: string): boolean => {
    return visibleSet.has(moduleId);
  };

  const visibleModules: ModuleDefinition[] = useMemo(() => {
    return MODULE_REGISTRY.filter((m) => visibleSet.has(m.id));
  }, [visibleSet]);

  const productName = useMemo(() => {
    let mode: string | string[] = process.env.NEXT_PUBLIC_PRODUCT_MODE ?? "all";
    const userAccess = user?.publicMetadata?.productAccess;
    if (userAccess) {
      mode = userAccess as string | string[];
    }

    const modeString = Array.isArray(mode) ? mode.join(",") : String(mode);
    if (modeString === "all" || modeString === "") return "Company TaxVelocity";
    if (modeString.includes("client-intelligence")) return "Client Intelligence";
    return "Company TaxVelocity";
  }, [user?.publicMetadata?.productAccess]);

  return {
    isLoaded,
    isModuleVisible,
    visibleModules,
    productName,
  };
}
