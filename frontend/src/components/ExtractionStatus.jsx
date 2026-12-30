import { AnimatePresence, motion } from 'framer-motion';
import { LoaderCircle } from 'lucide-react';

function ExtractionStatus({ message }) {
  return (
    <div
      role="status"
      className="fixed left-1/2 -translate-x-1/2 bottom-[calc(16px+env(safe-area-inset-bottom))] z-40 pointer-events-none"
    >
      <AnimatePresence>
        {message && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="flex items-center gap-1 bg-dark-green text-beige text-body-2 rounded-full px-2 py-1 shadow-lg whitespace-nowrap"
          >
            <LoaderCircle size={16} aria-hidden="true" className="motion-safe:animate-spin" />
            {message}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export default ExtractionStatus;
