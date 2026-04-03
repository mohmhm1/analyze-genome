import { Composition } from "remotion";
import { GenomicReport } from "./GenomicReport";
import { reportData } from "./data";

export const RemotionRoot: React.FC = () => {
  const slideCount = reportData.slides.length;
  const framesPerSlide = 300; // 10 seconds per slide at 30fps
  const totalFrames = slideCount * framesPerSlide;

  return (
    <Composition
      id="GenomicReport"
      component={GenomicReport}
      durationInFrames={totalFrames}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{
        slides: reportData.slides,
        framesPerSlide,
      }}
    />
  );
};
