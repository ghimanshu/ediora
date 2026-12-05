export type CitationMetadata={id?:string;title:string;[key:string]:unknown};
export const styles:string[];
export function formatCitation(metadata:CitationMetadata|undefined,style?:string):string;
export function createSelector(metadata:CitationMetadata):HTMLElement;
