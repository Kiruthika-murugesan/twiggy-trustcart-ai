// Representative food photography only. Identity, price, eligibility and ETA
// always come from the backend; image selection must never affect ordering.
import React from 'react';
export const cuisines = [
  ['South Indian','dosa'], ['Biryani','biryani'], ['North Indian','paneer'],
  ['Chinese','noodles'], ['Street Food','chaat'], ['Healthy','salad'],
  ['Seafood','fish'], ['Desserts','dessert'],
];
const cuisineImages = Object.fromEntries(cuisines);
const matches = [
  [/biryani/i,'biryani'], [/dosa/i,'dosa'], [/idli/i,'idli'],
  [/medu vada/i,'vada'], [/noodle|manchurian|fried rice|chilli paneer|kung pao/i,'noodles'],
  [/salad|sprouts|quinoa|millet|bowl/i,'salad'],
  [/fish|prawn|crab|seafood/i,'fish'],
  [/gulab|rasmalai|custard|brownie|chikki|dessert/i,'dessert'],
  [/chaat|puri|pav|dabeli|roll/i,'chaat'],
  [/chicken|mutton|rogan/i,'chicken'],
  [/paneer|dal makhani|kadai|chole|paratha/i,'paneer'],
  [/thali|rice|upma|khichdi/i,'thali'],
];
export function foodKey(name='', cuisine='') {
  return matches.find(([regex])=>regex.test(name))?.[1] || cuisineImages[cuisine] || 'thali';
}
export default function FoodImage({name='', cuisine='', kind, className='', eager=false}) {
  const key=kind || foodKey(name,cuisine);
  return <img className={'food-image '+className} src={import.meta.env.BASE_URL+'food/'+key+'.webp'}
    alt="" title="Representative food illustration; not a photo of this restaurant or exact dish."
    loading={eager?'eager':'lazy'} decoding="async"
    onError={e=>{const el=e.currentTarget;if(!el.dataset.fallback){el.dataset.fallback='true';el.src=import.meta.env.BASE_URL+'food/thali.webp';}}}/>;
}
