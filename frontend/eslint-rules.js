const noComments = {
  meta: {
    type: 'suggestion',
    schema: [],
    messages: {
      found: 'Do not leave comments in code. Delete it, and use clear names instead.',
    },
  },
  create(context) {
    return {
      Program() {
        for (const comment of context.sourceCode.getAllComments()) {
          context.report({ loc: comment.loc, messageId: 'found' });
        }
      },
    };
  },
};

export default {
  rules: {
    'no-comments': noComments,
  },
};
