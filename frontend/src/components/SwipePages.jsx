import { useLayoutEffect, useRef, useState } from 'react';

function SwipePages({ pages }) {
  const [activeIndex, setActiveIndex] = useState(0);
  const [activeHeight, setActiveHeight] = useState(null);
  const containerRef = useRef(null);
  const scrollerRef = useRef(null);

  useLayoutEffect(() => {
    const activePage = scrollerRef.current.children[activeIndex];
    const observer = new ResizeObserver(() => setActiveHeight(activePage.offsetHeight));
    observer.observe(activePage);
    return () => observer.disconnect();
  }, [activeIndex]);

  const handleScroll = () => {
    const { scrollLeft, clientWidth } = scrollerRef.current;
    const nearestIndex = Math.round(scrollLeft / clientWidth);
    if (nearestIndex === activeIndex) return;
    setActiveIndex(nearestIndex);
    if (containerRef.current.getBoundingClientRect().top < 0) {
      containerRef.current.scrollIntoView({ block: 'start' });
    }
  };

  const showPage = (index) => {
    const scroller = scrollerRef.current;
    scroller.scrollTo({ left: index * scroller.clientWidth, behavior: 'smooth' });
  };

  return (
    <div ref={containerRef}>
      <div className="sticky top-0 z-10 flex bg-beige">
        {pages.map(({ label }, index) => (
          <button
            key={label}
            type="button"
            onClick={() => showPage(index)}
            aria-current={index === activeIndex}
            className={`btn flex-1 text-dark-green border-b-2 cursor-pointer transition-colors ${
              index === activeIndex ? 'border-blue font-bold' : 'border-green/30 hover:border-green'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div
        ref={scrollerRef}
        onScroll={handleScroll}
        style={{ height: activeHeight ?? undefined }}
        className="flex items-start min-h-[50vh] overflow-x-auto overflow-y-hidden overscroll-x-contain
          snap-x snap-mandatory transition-[height] duration-200
          [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {pages.map(({ label, content }) => (
          <section key={label} aria-label={label} className="w-full shrink-0 snap-start snap-always pt-4 pb-10">
            {content}
          </section>
        ))}
      </div>
    </div>
  );
}

export default SwipePages;
