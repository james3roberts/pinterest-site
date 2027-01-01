import { supabase } from "./supabaseClient";

// Store a finished Pin picture and return its public address.
export async function uploadPinImage(file, title) {
  const path = `chatgpt/${crypto.randomUUID()}.${file.type === "image/jpeg" ? "jpg" : "png"}`;
  const bucket = supabase.storage.from("jrc-pins");
  if (!file.size) throw new Error("The picture is empty. Choose it again.");
  const { error } = await bucket.upload(path, file, { contentType: file.type });
  if (error) throw error;
  const url = bucket.getPublicUrl(path).data.publicUrl;
  const { error: mediaError } = await supabase.from("media_assets").insert({
    bucket: "jrc-pins", storage_path: path, public_url: url, mime_type: file.type,
    file_size: file.size, alt_text: `AI-generated image made with ChatGPT for ${title}`,
  });
  if (mediaError) throw mediaError;
  return url;
}
