import {
  MediaControlBar,
  MediaController,
  MediaFullscreenButton,
  MediaMuteButton,
  MediaPlayButton,
  MediaTimeDisplay,
  MediaTimeRange,
} from "media-chrome/react";
import type { CSSProperties } from "react";

/** Player do vídeo pronto (Media Chrome, MIT): controles discretos no tema do app, teclado e tela cheia nativos. */
export function VideoPlayer({ src, poster, label }: { src: string; poster?: string; label: string }) {
  const theme = {
    "--media-primary-color": "#ffffff",
    "--media-secondary-color": "transparent",
    "--media-control-background": "transparent",
    "--media-control-hover-background": "rgb(255 255 255 / 0.12)",
    "--media-range-track-background": "rgb(255 255 255 / 0.25)",
    "--media-range-bar-color": "#ffffff",
    "--media-range-thumb-background": "#ffffff",
    "--media-font-family": "Inter Variable, system-ui, sans-serif",
    "--media-font-size": "12px",
    "--media-control-padding": "10px 9px",
    width: "100%",
    height: "100%",
  } as CSSProperties;
  return (
    <MediaController style={theme} className="absolute inset-0" aria-label={label}>
      <video
        slot="media"
        key={src}
        src={src}
        poster={poster}
        playsInline
        preload="metadata"
        className="h-full w-full bg-black object-contain"
        data-testid="player"
      />
      <MediaControlBar style={{ background: "linear-gradient(to top, rgb(0 0 0 / .55), transparent)", padding: "18px 6px 6px" }}>
        <MediaPlayButton />
        <MediaTimeRange />
        <MediaTimeDisplay showDuration />
        <MediaMuteButton />
        <MediaFullscreenButton />
      </MediaControlBar>
    </MediaController>
  );
}
