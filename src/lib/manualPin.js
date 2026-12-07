export function extractPinterestPinId(value) {
  const raw = String(value || "").trim();
  if (!raw) return null;
  try {
    const url = new URL(raw);
    if (url.protocol !== "https:" || !["pinterest.com", "www.pinterest.com"].includes(url.hostname.toLowerCase())) return null;
    return url.pathname.match(/^\/pin\/([0-9]+)\/?$/i)?.[1] || null;
  } catch {
    return null;
  }
}

export function isInformationalPin(pin = {}) {
  return String(pin.daily_slot || pin.pin_type || "").toLowerCase() === "informational";
}

export function canManuallyPublishPin(pin = {}) {
  const hasCoreContent = Boolean(
    String(pin.title || "").trim()
    && String(pin.description || "").trim()
    && String(pin.image_url || "").trim()
  );
  if (!hasCoreContent) return false;
  return isInformationalPin(pin) || Boolean(String(pin.destination_url || "").trim());
}

export function buildManualPinPackage({ title, description, destinationUrl, boardName, informational = false }) {
  const destination = String(destinationUrl || "").trim();
  const lines = [
    String(title || "").trim(),
    String(description || "").trim(),
    destination
      ? `Destination: ${destination}`
      : informational
        ? "Destination: No link (informational Pin)"
        : "Destination: Not set",
    `Board: ${String(boardName || "").trim()}`,
  ];
  return lines.join("\n\n");
}
