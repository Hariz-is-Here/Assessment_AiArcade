export interface GameInfo {
  key: 'mystery' | 'kitchen' | 'quiz'
  name: string
  icon: string
  hero: string
  props: [string, string]
  colour: string
  framework: string
  rules: string
  ranking: string
}

export const GAMES: GameInfo[] = [
  {
    key: 'mystery', name: 'Midnight Mansion', icon: 'icon:candle', hero: 'char:detective', props: ['bookshelf', 'clock'], colour: 'var(--mystery)', framework: 'LangChain + LangGraph',
    rules: 'A tycoon lies dead in a storm-locked mansion. Question five suspects, search the rooms, read the case files, then accuse one person and one weapon. You get 12 questions.',
    ranking: 'Most cases solved, then fewest questions used',
  },
  {
    key: 'kitchen', name: 'Fridge Wars', icon: 'icon:pan', hero: 'char:chef', props: ['fridge', 'kitchenStove'], colour: 'var(--kitchen)', framework: 'CrewAI',
    rules: 'Type your leftovers and allergies. An AI kitchen crew inspects, cooks and reviews, and a tough critic scores the dish. Below 7 out of 10 it goes back, at most twice.',
    ranking: 'Highest total critic score for served dishes, then fewest redos',
  },
  {
    key: 'quiz', name: 'Quiz Showdown', icon: 'icon:bolt', hero: 'char:host', props: ['lectern', 'podium:joker'], colour: 'var(--quiz)', framework: 'Google ADK',
    rules: 'Five rounds against three AI contestants who answer at the same moment. 30 seconds a question, 10 points a right answer, 5 extra if you answer within 5 seconds.',
    ranking: 'Most total points, then most games finished',
  },
]

export const gameByKey = (key: string) => GAMES.find(game => game.key === key)
