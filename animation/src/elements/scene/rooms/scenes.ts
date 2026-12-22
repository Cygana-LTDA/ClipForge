/** The rooms as components of the catalog: a name each, because the registry pairs an entry with a name. */
import { labRoom } from './lab.ts';
import { receptionRoom } from './reception.ts';
import { roomScene } from './RoomScene.tsx';
import { serverRoom } from './servers.ts';
import { supportRoom } from './support.ts';
import { teamRoom } from './team.ts';

export const TeamRoom = roomScene(teamRoom);
export const SupportRoom = roomScene(supportRoom);
export const ServerRoom = roomScene(serverRoom);
export const LabRoom = roomScene(labRoom);
export const ReceptionRoom = roomScene(receptionRoom);
