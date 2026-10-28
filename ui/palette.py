"""Shared UI colors for character role references.

Graph relationship and scene status colors belong in separate mappings because
they communicate different meanings.
"""

from domain.models import CharacterRole


DEFAULT_CHARACTER_ROLE_COLOR = "#CBD5E1"

CHARACTER_ROLE_COLORS: dict[CharacterRole, str] = {
    CharacterRole.HERO: "#4ADE80",
    CharacterRole.DLC_HERO: "#86EFAC",
    CharacterRole.VILLAIN: "#FB7185",
    CharacterRole.DLC_VILLAIN: "#FDA4AF",
    CharacterRole.SUPPORTING: "#60A5FA",
    CharacterRole.DLC_SUPPORTING: "#93C5FD",
    CharacterRole.NPC: "#FBBF24",
    CharacterRole.DLC_NPC: "#FDE68A",
    CharacterRole.ONE_OFF: "#C4B5FD",
    CharacterRole.DLC_ONE_OFF: "#DDD6FE",
}


def character_role_color(role: CharacterRole) -> str:
    """Return the UI color for a role, or a neutral fallback for new roles."""
    return CHARACTER_ROLE_COLORS.get(role, DEFAULT_CHARACTER_ROLE_COLOR)
