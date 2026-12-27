// Keep only boards that have at least one posted Pin with a picture.
export async function withPostedPins(supabase, boards) {
  const names = new Set();
  for (let offset = 0; ; offset += 500) {
    const { data, error } = await supabase.from("pinterest_pins").select("board_name")
      .in("status", ["published", "manual_published"]).not("image_url", "is", null)
      .order("id").range(offset, offset + 499);
    if (error) throw error;
    (data || []).forEach((pin) => names.add(pin.board_name));
    if ((data || []).length < 500) break;
  }
  return (boards || []).filter((board) => names.has(board.board_name));
}
