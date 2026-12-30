import { motion, useReducedMotion } from 'framer-motion';

function Collapsible({ children }) {
  const reducedMotion = useReducedMotion();

  return (
    <motion.div
      initial={{ height: 0, opacity: 0, overflow: 'hidden' }}
      animate={{ height: 'auto', opacity: 1, transitionEnd: { overflow: 'visible' } }}
      exit={{ height: 0, opacity: 0, overflow: 'hidden' }}
      transition={{ duration: reducedMotion ? 0 : 0.25, ease: 'easeOut' }}
    >
      {children}
    </motion.div>
  );
}

export default Collapsible;
