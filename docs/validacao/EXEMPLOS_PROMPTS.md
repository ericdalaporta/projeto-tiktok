# Exemplos de pedidos aos modelos de vídeo (gerados pelo código, sem envio)

Gerados por `criador.prompt_video` com a mesma ação pedida pelo roteiro ("Hands tilt the product slightly toward the light"). Nada foi enviado a provedor nenhum. A **qualidade do resultado não foi validada**: isto mostra o que o app pede, não o que o modelo entrega.

O que observar:
- produto apoiado (RAM): a ação com mãos vira movimento só de câmera (a foto não tem mão);
- risco alto: instruções específicas para conectores, texto e itens repetidos;
- Hailuo (família MiniMax): câmera entre colchetes e lista "Avoid"; Mischief, LongCat e Wan: formato sujeito → câmera → cenário → estilo;
- a identidade do produto vai em inglês (campo `aparencia_en` da análise), como o resto do pedido.

## Memória RAM (risco alto: conectores e texto; produto apoiado, sem mão)

### Mischief 1 480p (`tbc/mischief-1/image-to-video`, 1543 caracteres)

```
The product stays exactly where it is in the first frame; only the camera moves, slowly and smoothly. No hands or new objects enter the frame. Camera: slow handheld push-in toward the product, close-up. Same setting, surface and light as the first frame. Style: smartphone close-up of the product exactly as it is placed in the first frame. The product is exactly the one in the first frame: two black RAM modules with heat spreaders and gold contact pins. Visible branding/text: white 'DDR4 16GB' label in the center - keep it identical, same position, never rewritten. Keep the same number of items, shape, proportions, colors, finish and packaging for the whole clip; never redraw, morph, bend or relabel it. Connector pins and contact edges stay straight, evenly spaced and unchanged. Printed or engraved text and logos stay exactly as in the first frame; never redraw them. Keep the exact same number of identical items, side by side as in the first frame. Reflections move softly with the light; the surface shape does not change. Minimal motion: keep the visible face of the product toward the camera the whole time. Authentic UGC shot on a smartphone at home in Brazil: natural window light, true-to-life colors, no color grading, real-time speed, subtle handheld camera motion, everyday background, not a studio ad. No hands appear unless they are already in the first frame; one continuous take with smooth physical motion, no cuts, nothing appears or disappears. No on-screen text, captions, watermark or added logos; nobody speaks.
```

### LongCat 480p (`fal-ai/longcat-video/distilled/image-to-video/480p`, 1543 caracteres)

```
The product stays exactly where it is in the first frame; only the camera moves, slowly and smoothly. No hands or new objects enter the frame. Camera: slow handheld push-in toward the product, close-up. Same setting, surface and light as the first frame. Style: smartphone close-up of the product exactly as it is placed in the first frame. The product is exactly the one in the first frame: two black RAM modules with heat spreaders and gold contact pins. Visible branding/text: white 'DDR4 16GB' label in the center - keep it identical, same position, never rewritten. Keep the same number of items, shape, proportions, colors, finish and packaging for the whole clip; never redraw, morph, bend or relabel it. Connector pins and contact edges stay straight, evenly spaced and unchanged. Printed or engraved text and logos stay exactly as in the first frame; never redraw them. Keep the exact same number of identical items, side by side as in the first frame. Reflections move softly with the light; the surface shape does not change. Minimal motion: keep the visible face of the product toward the camera the whole time. Authentic UGC shot on a smartphone at home in Brazil: natural window light, true-to-life colors, no color grading, real-time speed, subtle handheld camera motion, everyday background, not a studio ad. No hands appear unless they are already in the first frame; one continuous take with smooth physical motion, no cuts, nothing appears or disappears. No on-screen text, captions, watermark or added logos; nobody speaks.
```

### Wan 2.6 Flash (`wan/v2.6/image-to-video/flash`, 1543 caracteres)

```
The product stays exactly where it is in the first frame; only the camera moves, slowly and smoothly. No hands or new objects enter the frame. Camera: slow handheld push-in toward the product, close-up. Same setting, surface and light as the first frame. Style: smartphone close-up of the product exactly as it is placed in the first frame. The product is exactly the one in the first frame: two black RAM modules with heat spreaders and gold contact pins. Visible branding/text: white 'DDR4 16GB' label in the center - keep it identical, same position, never rewritten. Keep the same number of items, shape, proportions, colors, finish and packaging for the whole clip; never redraw, morph, bend or relabel it. Connector pins and contact edges stay straight, evenly spaced and unchanged. Printed or engraved text and logos stay exactly as in the first frame; never redraw them. Keep the exact same number of identical items, side by side as in the first frame. Reflections move softly with the light; the surface shape does not change. Minimal motion: keep the visible face of the product toward the camera the whole time. Authentic UGC shot on a smartphone at home in Brazil: natural window light, true-to-life colors, no color grading, real-time speed, subtle handheld camera motion, everyday background, not a studio ad. No hands appear unless they are already in the first frame; one continuous take with smooth physical motion, no cuts, nothing appears or disappears. No on-screen text, captions, watermark or added logos; nobody speaks.
```

### Hailuo 02 Fast (`fal-ai/minimax/hailuo-02-fast/image-to-video`, 1587 caracteres)

```
close-up, smartphone close-up of the product exactly as it is placed in the first frame. The product stays exactly where it is in the first frame; only the camera moves, slowly and smoothly. No hands or new objects enter the frame. [Push in] Same setting, surface and light as the first frame. The product is exactly the one in the first frame: two black RAM modules with heat spreaders and gold contact pins. Visible branding/text: white 'DDR4 16GB' label in the center - keep it identical, same position, never rewritten. Keep the same number of items, shape, proportions, colors, finish and packaging for the whole clip; never redraw, morph, bend or relabel it. Connector pins and contact edges stay straight, evenly spaced and unchanged. Printed or engraved text and logos stay exactly as in the first frame; never redraw them. Keep the exact same number of identical items, side by side as in the first frame. Reflections move softly with the light; the surface shape does not change. Minimal motion: keep the visible face of the product toward the camera the whole time. Authentic UGC shot on a smartphone at home in Brazil: natural window light, true-to-life colors, no color grading, real-time speed, subtle handheld camera motion, everyday background, not a studio ad. No hands appear unless they are already in the first frame; one continuous take with smooth physical motion, no cuts, nothing appears or disappears. No on-screen text, captions, watermark or added logos; nobody speaks. Avoid: warped or melting product, changing logo or text, extra fingers, cinematic grading.
```

## Garrafa térmica (risco baixo, na mão)

### Mischief 1 480p (`tbc/mischief-1/image-to-video`, 852 caracteres)

```
Hands tilt the product slightly toward the light. Camera: slow handheld push-in toward the product, close-up. Same setting, surface, light and hands as the first frame. Style: hands-only close-up demonstration. The product is exactly the one in the first frame: matte blue bottle with a black lid. Keep the same number of items, shape, proportions, colors, finish and packaging for the whole clip; never redraw, morph, bend or relabel it. Authentic UGC shot on a smartphone at home in Brazil: natural window light, true-to-life colors, no color grading, real-time speed, subtle natural hand motion, everyday background, not a studio ad. Hands look natural, five fingers, stable plausible grip; one continuous take with smooth physical motion, no cuts, nothing appears or disappears. No on-screen text, captions, watermark or added logos; nobody speaks.
```

### LongCat 480p (`fal-ai/longcat-video/distilled/image-to-video/480p`, 852 caracteres)

```
Hands tilt the product slightly toward the light. Camera: slow handheld push-in toward the product, close-up. Same setting, surface, light and hands as the first frame. Style: hands-only close-up demonstration. The product is exactly the one in the first frame: matte blue bottle with a black lid. Keep the same number of items, shape, proportions, colors, finish and packaging for the whole clip; never redraw, morph, bend or relabel it. Authentic UGC shot on a smartphone at home in Brazil: natural window light, true-to-life colors, no color grading, real-time speed, subtle natural hand motion, everyday background, not a studio ad. Hands look natural, five fingers, stable plausible grip; one continuous take with smooth physical motion, no cuts, nothing appears or disappears. No on-screen text, captions, watermark or added logos; nobody speaks.
```

### Wan 2.6 Flash (`wan/v2.6/image-to-video/flash`, 852 caracteres)

```
Hands tilt the product slightly toward the light. Camera: slow handheld push-in toward the product, close-up. Same setting, surface, light and hands as the first frame. Style: hands-only close-up demonstration. The product is exactly the one in the first frame: matte blue bottle with a black lid. Keep the same number of items, shape, proportions, colors, finish and packaging for the whole clip; never redraw, morph, bend or relabel it. Authentic UGC shot on a smartphone at home in Brazil: natural window light, true-to-life colors, no color grading, real-time speed, subtle natural hand motion, everyday background, not a studio ad. Hands look natural, five fingers, stable plausible grip; one continuous take with smooth physical motion, no cuts, nothing appears or disappears. No on-screen text, captions, watermark or added logos; nobody speaks.
```

### Hailuo 02 Fast (`fal-ai/minimax/hailuo-02-fast/image-to-video`, 896 caracteres)

```
close-up, hands-only close-up demonstration. Hands tilt the product slightly toward the light. [Push in] Same setting, surface, light and hands as the first frame. The product is exactly the one in the first frame: matte blue bottle with a black lid. Keep the same number of items, shape, proportions, colors, finish and packaging for the whole clip; never redraw, morph, bend or relabel it. Authentic UGC shot on a smartphone at home in Brazil: natural window light, true-to-life colors, no color grading, real-time speed, subtle natural hand motion, everyday background, not a studio ad. Hands look natural, five fingers, stable plausible grip; one continuous take with smooth physical motion, no cuts, nothing appears or disappears. No on-screen text, captions, watermark or added logos; nobody speaks. Avoid: warped or melting product, changing logo or text, extra fingers, cinematic grading.
```
