# Residents sprite atlas V1

`residents-v1.png` is a transparent image generated with the built-in image generation tool for AI Aquarium on 2026-11-22. The source is preserved in the user's generated-images directory. This is game artwork, not an authoritative simulation resource.

Layout: 10 columns (Ana, Bruno, Caio, Diana, Elisa, Felipe, Giovana, Hugo, Iara, João), 4 rows (left stride, neutral, right stride, neutral). The runtime measures each cell's alpha bounds once, registers named Phaser frames and aligns their feet. Display height is 48 world pixels; walking advances every 160 ms. Non-walking actions use the neutral frame plus existing action motions. Eating and purchasing add small factual action props. This first atlas is front-facing; it does not yet include side/back views or dedicated hand-drawn action sequences.

Generation prompt specification: transparent regular 10-column, 4-row sprite atlas for a cozy pastel 2D town; four front-facing walking poses per character; consistent scale and foot baseline; rounded pixel-inspired illustration, muted outlines and two-tone shading; no text, floor or shadow. Preserve the ten existing catalog identities, skin/hair/clothing/accent colors, hair styles and accessories. Alternate feet and arms across the four rows. See `visuals.ts` for the fixed identity palette.

The original procedural characters remain available if the image cannot load. UI portraits still use the original palette-based avatar. No image calls or external AI services run inside the game.
