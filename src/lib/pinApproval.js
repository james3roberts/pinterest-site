export function isHttpsUrl(value) {
  if (typeof value !== "string" || !value.trim()) return false;
  try {
    const url = new URL(value.trim());
    return url.protocol === "https:" && Boolean(url.hostname) && !url.username && !url.password;
  } catch {
    return false;
  }
}

export function validatePinForApproval({ title, description, imageUrl, destinationUrl, informational = false, photoVerified = false, artworkVerified = false }) {
  const errors = [];
  const cleanTitle = typeof title === "string" ? title.trim() : "";
  const cleanDescription = typeof description === "string" ? description.trim() : "";

  if (!cleanTitle) errors.push("Add a Pin title.");
  else if (cleanTitle.length > 100) errors.push("Pin titles must be 100 characters or fewer.");

  if (!cleanDescription) errors.push("Add a Pin description.");
  else if (cleanDescription.length > 500) errors.push("Pin descriptions must be 500 characters or fewer.");

  if (!isHttpsUrl(imageUrl)) errors.push("Add a valid HTTPS image URL.");
  if (!photoVerified && !artworkVerified) errors.push("Use verified JRC artwork or a licensed photo from the JRC media library before approving this Pin.");
  const hasDestination = typeof destinationUrl === "string" && destinationUrl.trim().length > 0;
  if (!informational && !hasDestination) errors.push("Add a valid HTTPS destination URL.");
  else if (hasDestination && !isHttpsUrl(destinationUrl)) errors.push("Add a valid HTTPS destination URL.");

  return errors;
}

export function matchesPublishedGuideDestination({ destinationUrl, publicBase, slug }) {
  if (!isHttpsUrl(destinationUrl) || !isHttpsUrl(publicBase) || typeof slug !== "string" || !slug.trim()) {
    return false;
  }
  try {
    const destination = new URL(destinationUrl.trim());
    const base = new URL(publicBase.trim());
    return destination.origin === base.origin
      && destination.pathname === `/guides/${slug.trim()}`
      && !destination.search
      && !destination.hash;
  } catch {
    return false;
  }
}
