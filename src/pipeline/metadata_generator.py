"""Metadata generation for platform-specific publishing."""

from __future__ import annotations

from src.models.schemas import PlatformMetadata, Script, ScriptMetadata


class MetadataGenerator:
    """Ensure metadata is complete and platform-compliant."""

    @staticmethod
    def finalize(script: Script) -> ScriptMetadata:
        """Validate and finalize metadata for all platforms."""
        meta = script.metadata

        # YouTube: ensure #Shorts tag and title length
        yt = meta.youtube
        if yt.title and len(yt.title) > 100:
            yt.title = yt.title[:97] + "..."
        if yt.description and "#Shorts" not in yt.description:
            yt.description += "\n\n#Shorts"
        if not yt.tags:
            yt.tags = ["shorts", script.topic_id]

        # Instagram: ensure hashtags in caption
        ig = meta.instagram
        if ig.hashtags and ig.caption:
            existing = ig.caption.lower()
            missing = [h for h in ig.hashtags if f"#{h.lstrip('#').lower()}" not in existing]
            if missing:
                hashtag_str = " ".join(f"#{h.lstrip('#')}" for h in missing[:20])
                ig.caption = f"{ig.caption}\n\n{hashtag_str}"
        if ig.caption and len(ig.caption) > 2200:
            ig.caption = ig.caption[:2197] + "..."

        # TikTok: enforce limits
        tt = meta.tiktok
        if tt.caption and len(tt.caption) > 300:
            tt.caption = tt.caption[:297] + "..."
        tt.hashtags = tt.hashtags[:5]

        return ScriptMetadata(youtube=yt, instagram=ig, tiktok=tt)
