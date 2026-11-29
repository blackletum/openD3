/*
===========================================================================

openD3 weapon wheel
Copyright (C) 2026 DarkMatter Productions

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version.

===========================================================================
*/

#include "../idlib/precompiled.h"
#pragma hdrstop

#include "Game_local.h"

/*
===============================================================================

	The weapon wheel (docs/dev/weapon-wheel.md).

	The GUI, guis/weaponwheel.gui, is written by tools/ui/build_doom3_weapon_wheel.py
	with every window placed; the game feeds it state (colours, strings, the
	burn-in progress of each stroke) and draws it with the real clock. The
	point geometry here and in the generator must agree: points 36 degrees
	apart clockwise from the top, even points on the inner pentagon.

===============================================================================
*/

static idCVar g_weaponWheelSlowMo( "g_weaponWheelSlowMo", "0.3", CVAR_GAME | CVAR_ARCHIVE | CVAR_FLOAT,
	"single-player world speed while the weapon wheel is open; 1 keeps full speed (never applied in multiplayer)", 0.1f, 1.0f );
static idCVar g_weaponWheelMouseSpeed( "g_weaponWheelMouseSpeed", "0.9", CVAR_GAME | CVAR_ARCHIVE | CVAR_FLOAT,
	"weapon wheel cursor speed for the mouse, in canvas units per mouse count (the raw motion, whatever the view's sensitivity)", 0.1f, 8.0f );
static idCVar g_weaponWheelTap( "g_weaponWheelTap", "9", CVAR_GAME | CVAR_ARCHIVE | CVAR_INTEGER,
	"impulse a short tap of the weapon wheel button sends: 9 is retail Doom 3's Q (the soul cube), -1 none", -1, 63 );
static idCVar g_weaponWheelDebug( "g_weaponWheelDebug", "0", CVAR_GAME | CVAR_BOOL,
	"log the weapon wheel's opening, lit points and picks" );
static idCVar g_weaponWheelPentagram( "g_weaponWheelPentagram", "0", CVAR_GAME | CVAR_ARCHIVE | CVAR_BOOL,
	"1 draws the weapon wheel as Hell's pentagram; 0 in the style of Doom 3's HUD" );

static_assert( MAX_WEAPONS <= WEAPONWHEEL_SLOTS, "the weapon wheel holds MAX_WEAPONS slots" );

static const int	WHEEL_SHOW_DELAY_MS		= 120;		// a hold this long draws the sigil
static const int	WHEEL_TAP_MS			= 200;		// a release sooner than this is a tap
// the cursor's travel ends on each wheel's outer rim (canvas units): the HUD
// cells' outer edge, the pentagram's circle
static const float	WHEEL_RIM_HUD			= 150.0f;
static const float	WHEEL_RIM_PENTAGRAM		= 124.0f;
static const float	WHEEL_MOUSE_DEAD_ZONE	= 0.27f;	// of the rim: the mouse's cursor lights nothing inside it
static const float	WHEEL_REST_REACH		= 0.75f;	// of the rim: where a stepped or let-go point holds the cursor
static const float	WHEEL_STICK_THRESHOLD	= 0.35f;	// the engine's radial threshold (sdl3_backend.cpp)
static const float	WHEEL_CENTER_X			= 320.0f;
static const float	WHEEL_CENTER_Y			= 240.0f;
static const int	WHEEL_OPEN_MS			= 150;
static const int	WHEEL_CLOSE_MS			= 110;
static const int	WHEEL_SLOWMO_MS			= 120;

// local sound channels for PlayShaderDirectly
static const int	WHEEL_CHANNEL_OPEN		= 50;
static const int	WHEEL_CHANNEL_WHISPER	= 51;
static const int	WHEEL_CHANNEL_TICK		= 52;
static const int	WHEEL_CHANNEL_TAKE		= 53;

// The two styles (g_weaponWheelPentagram): the same points, picks, focus and
// slow-down, drawn by their own GUI in their own colours, with their own sounds.
enum {
	WHEEL_STYLE_HUD = 0,
	WHEEL_STYLE_PENTAGRAM,
	WHEEL_STYLE_COUNT
};
enum {
	WHEEL_SOUND_OPEN = 0,
	WHEEL_SOUND_WHISPER,
	WHEEL_SOUND_TICK,
	WHEEL_SOUND_TAKE,
	WHEEL_SOUND_COUNT
};

typedef struct {
	const char *	gui;
	const char *	sounds[ WHEEL_SOUND_COUNT ];
	idVec3			owned;			// an owned weapon's icon
	idVec3			hot;			// the lit point
	idVec3			chalk;			// a weapon not yet found
	idVec3			dry;			// out of ammunition
	idVec3			digit;			// ammunition
	idVec3			name;			// the centre's name, at rest
	idVec3			nameHot;
	float			veil[ 2 ];		// single player, multiplayer
} wheelStyle_t;

// colours: the HUD's from ui-visual-design.md 10.2; the pentagram's are fire
static const wheelStyle_t wheelStyles[ WHEEL_STYLE_COUNT ] = {
	{	"guis/weaponwheel.gui",
		{ "opend3_wheel_open", NULL, "opend3_wheel_tick", "opend3_wheel_take" },
		idVec3( 0.70f, 1.00f, 1.00f ),		// hud.icon
		idVec3( 0.92f, 1.00f, 1.00f ),
		idVec3( 0.30f, 0.60f, 0.60f ),		// hud.icon at its faint end
		idVec3( 1.00f, 0.60f, 0.20f ),		// amber: the HUD's warning hue
		idVec3( 0.67f, 0.70f, 0.70f ),		// hud.digit
		idVec3( 0.25f, 0.40f, 0.40f ),		// hud.caption
		idVec3( 0.60f, 1.00f, 0.90f ),		// hud.gain.name
		{ 0.10f, 0.06f } },
	{	"guis/weaponwheel_pentagram.gui",
		{ "opend3_pentagram_open", "opend3_pentagram_whisper", "opend3_pentagram_tick", "opend3_pentagram_take" },
		idVec3( 1.00f, 0.48f, 0.12f ),		// fire
		idVec3( 1.00f, 0.86f, 0.55f ),		// hot gold
		idVec3( 0.80f, 0.74f, 0.66f ),		// bone chalk
		idVec3( 0.55f, 0.12f, 0.08f ),		// smouldering
		idVec3( 1.00f, 0.90f, 0.78f ),
		idVec3( 1.00f, 0.90f, 0.78f ),
		idVec3( 1.00f, 0.86f, 0.55f ),
		{ 0.12f, 0.06f } },
};

// the HUD style's cells (ui-visual-design.md 10.2)
static const idVec3 hudPlate( 0.09f, 0.26f, 0.26f );		// hud.plate
static const idVec3 hudBox( 0.30f, 0.80f, 0.70f );		// hud.box
static const idVec3 hudFrame( 0.25f, 0.45f, 0.40f );		// hud.frame
static const idVec3 hudFrameHot( 0.70f, 1.00f, 1.00f );
static const idVec3 hudWarn( 0.80f, 0.50f, 0.15f );
static const idVec3 hudFlash( 1.00f, 1.00f, 1.00f );		// hud.flash

// The points, clockwise from the top. Each lists weapon definitions by name,
// preferred first: the two games number their def_weapon slots differently,
// and Resurrection of Evil pairs fists with the grabber and the two shotguns
// (its own weapontoggle lists). The order is the number row: point n is key
// n + 1, and the last point is retail's Q.
static const char *const wheelPointWeapons[ WEAPONWHEEL_POINTS ][ WEAPONWHEEL_VARIANTS ] = {
	{ "weapon_chainsaw", "weapon_grabber", "weapon_fists", NULL },
	{ "weapon_pistol", NULL, NULL, NULL },
	{ "weapon_shotgun_double", "weapon_shotgun", NULL, NULL },
	{ "weapon_machinegun", NULL, NULL, NULL },
	{ "weapon_chaingun", NULL, NULL, NULL },
	{ "weapon_handgrenade", NULL, NULL, NULL },
	{ "weapon_plasmagun", NULL, NULL, NULL },
	{ "weapon_rocketlauncher", NULL, NULL, NULL },
	{ "weapon_bfg", NULL, NULL, NULL },
	{ "weapon_soulcube", "weapon_bloodstone_passive", NULL, NULL },
};

// Weapons never on the wheel: the flashlight keeps its toggle key, the PDA is
// not a weapon, and the artifact moves between its powered states itself.
static const char *const wheelExcluded[] = {
	"weapon_flashlight", "weapon_flashlight_new", "weapon_pda",
	"weapon_bloodstone_active1", "weapon_bloodstone_active2", "weapon_bloodstone_active3",
};

// Retail Doom 3's line-art weapon icons (guis/hud.gui uses the same), drawn
// at half their tile size as the HUD does; wide icons are 128x64 tiles.
typedef struct {
	const char *	weapon;
	const char *	icon;
	bool			wide;
} wheelIcon_t;

static const wheelIcon_t wheelIcons[] = {
	{ "weapon_fists",			"guis/assets/hud/icons/fistw",				false },
	{ "weapon_chainsaw",		"guis/assets/hud/icons/chainsaww",			true },
	{ "weapon_pistol",			"guis/assets/hud/icons/pistolw",			false },
	{ "weapon_shotgun",			"guis/assets/hud/icons/shotgunw",			true },
	{ "weapon_machinegun",		"guis/assets/hud/icons/machinegunw",		true },
	{ "weapon_chaingun",		"guis/assets/hud/icons/chaingunw",			true },
	{ "weapon_handgrenade",		"guis/assets/hud/icons/grenadew",			false },
	{ "weapon_plasmagun",		"guis/assets/hud/icons/plasmagunw",			true },
	{ "weapon_rocketlauncher",	"guis/assets/hud/icons/rocketlauncherw",	true },
	{ "weapon_bfg",				"guis/assets/hud/icons/bfgw",				true },
	{ "weapon_soulcube",		"guis/assets/hud/icons/scubew",				false },
};

static bool WheelExcluded( const char *weapon ) {
	for ( int i = 0; i < (int)( sizeof( wheelExcluded ) / sizeof( wheelExcluded[0] ) ); i++ ) {
		if ( !idStr::Icmp( weapon, wheelExcluded[i] ) ) {
			return true;
		}
	}
	return false;
}

static int WheelRealMs( void ) {
	return sys->Milliseconds();
}

static float WheelClamp01( float value ) {
	return idMath::ClampFloat( 0.0f, 1.0f, value );
}

// an ember's flicker: a few unrelated sines, 0.64 to 1
static float WheelFlicker( int nowMs, float seed ) {
	const float t = (float)nowMs;
	const float wave = 0.5f * idMath::Sin( t * 0.013f + seed * 1.7f ) + 0.3f * idMath::Sin( t * 0.031f + seed * 4.1f ) + 0.2f * idMath::Sin( t * 0.071f + seed * 2.3f );
	return 0.82f + 0.18f * wave;
}

static bool WheelReducedMotion( void ) {
	return cvarSystem->GetCVarBool( "ui_retainedReducedMotion" );
}

/*
================
idWeaponWheel::idWeaponWheel
================
*/
idWeaponWheel::idWeaponWheel() {
	owner = NULL;
	gui = NULL;
	for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
		points[p].numSlots = 0;
		points[p].remembered = -1;
		heat[p] = 0.0f;
	}
	for ( int i = 0; i < MAX_WEAPONS; i++ ) {
		slotDefs[i] = NULL;
		slotIconWide[i] = false;
	}
	holding = false;
	consumed = false;
	shown = false;
	holdStartMs = 0;
	shownMs = 0;
	lastAngles[0] = lastAngles[1] = 0;
	lastMouse[0] = lastMouse[1] = 0;
	cursor.Zero();
	stickMode = false;
	aim.Zero();
	aimLive = false;
	dot.Zero();
	dotMs = 0;
	attackWasDown = false;
	lit = -1;
	steppedSlot = -1;
	loggedWeapon = -1;
	lastDrawMs = 0;
	openFrac = 0.0f;
	timeScale = 1.0f;
	takeFlash = 0.0f;
	takePoint = -1;
	guis[0] = guis[1] = NULL;
	style = WHEEL_STYLE_HUD;
	scratchMaterial = NULL;
	for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
		litStartMs[p] = 0;
	}
	softFocus = 0.0f;
	wheelOffset = 0.0f;
	loggedFocus = false;
}

/*
================
idWeaponWheel::Init
================
*/
void idWeaponWheel::Init( idPlayer *player ) {
	Shutdown();
	owner = player;
	gui = NULL;
	Resolve();

	if ( owner == NULL || owner->entityNumber != gameLocal.localClientNum ) {
		return;
	}
	for ( int i = 0; i < WHEEL_STYLE_COUNT; i++ ) {
		guis[i] = uiManager->FindGui( wheelStyles[i].gui, true, false, true );
		for ( int k = 0; k < WHEEL_SOUND_COUNT; k++ ) {
			if ( wheelStyles[i].sounds[k] != NULL ) {
				declManager->FindSound( wheelStyles[i].sounds[k] );
			}
		}
	}
	SelectStyle();
	scratchMaterial = declManager->FindMaterial( "_scratch" );
	// precache what the first opening would otherwise load
	for ( int i = 0; i < MAX_WEAPONS; i++ ) {
		if ( slotIcons[i].Length() ) {
			declManager->FindMaterial( slotIcons[i] );
		}
	}
	declManager->FindMaterial( "guis/assets/hud/icons/scube2w" );
}

/*
================
idWeaponWheel::SelectStyle

The style g_weaponWheelPentagram asks for; it changes only while the wheel is closed.
================
*/
void idWeaponWheel::SelectStyle( void ) {
	const int wanted = g_weaponWheelPentagram.GetBool() ? WHEEL_STYLE_PENTAGRAM : WHEEL_STYLE_HUD;
	if ( guis[ wanted ] == NULL ) {
		return;
	}
	if ( gui != guis[ wanted ] ) {
		style = wanted;
		gui = guis[ wanted ];
		gui->Activate( true, WheelRealMs() );
	}
}

/*
================
idWeaponWheel::PlaySound
================
*/
void idWeaponWheel::PlaySound( int which, int channel ) {
	const char *shader = wheelStyles[ style ].sounds[ which ];
	if ( shader != NULL ) {
		gameSoundWorld->PlayShaderDirectly( shader, channel );
	}
}

/*
================
idWeaponWheel::Light

A point lights: the tick, and the moment its flash starts.
================
*/
void idWeaponWheel::Light( int point, int nowMs ) {
	litStartMs[ point ] = nowMs;
	PlaySound( WHEEL_SOUND_TICK, WHEEL_CHANNEL_TICK );
}

/*
================
idWeaponWheel::Shutdown
================
*/
void idWeaponWheel::Shutdown( void ) {
	if ( holding || shown ) {
		cvarSystem->SetCVarInteger( "ui_radialOwner", 0 );
	}
	holding = false;
	consumed = false;
	shown = false;
	lit = -1;
	steppedSlot = -1;
	openFrac = 0.0f;
	takeFlash = 0.0f;
	for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
		heat[p] = 0.0f;
	}
	if ( timeScale != 1.0f ) {
		ApplyTimeScale( 1.0f );
	}
}

/*
================
idWeaponWheel::Resolve

Puts each of the owner's def_weapon<n> on the point that names it. A cycling
weapon no point names (a mod's) goes to a point this game leaves empty, or
else joins point (slot mod 10).
================
*/
void idWeaponWheel::Resolve( void ) {
	for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
		points[p].numSlots = 0;
		points[p].remembered = -1;
	}
	for ( int i = 0; i < MAX_WEAPONS; i++ ) {
		slotDefs[i] = NULL;
		slotIcons[i].Clear();
		slotIconWide[i] = false;
	}
	if ( owner == NULL ) {
		return;
	}

	int pointOfSlot[ MAX_WEAPONS ];
	int rankOfSlot[ MAX_WEAPONS ];
	for ( int i = 0; i < MAX_WEAPONS; i++ ) {
		pointOfSlot[i] = -1;
		rankOfSlot[i] = WEAPONWHEEL_VARIANTS;
		const char *weap = owner->spawnArgs.GetString( va( "def_weapon%d", i ) );
		if ( !weap[0] || WheelExcluded( weap ) ) {
			continue;
		}
		slotDefs[i] = gameLocal.FindEntityDef( weap, false );
		if ( slotDefs[i] == NULL ) {
			continue;
		}
		for ( int p = 0; p < WEAPONWHEEL_POINTS && pointOfSlot[i] < 0; p++ ) {
			for ( int v = 0; v < WEAPONWHEEL_VARIANTS && wheelPointWeapons[p][v] != NULL; v++ ) {
				if ( !idStr::Icmp( weap, wheelPointWeapons[p][v] ) ) {
					pointOfSlot[i] = p;
					rankOfSlot[i] = v;
					break;
				}
			}
		}
		for ( int k = 0; k < (int)( sizeof( wheelIcons ) / sizeof( wheelIcons[0] ) ); k++ ) {
			if ( !idStr::Icmp( weap, wheelIcons[k].weapon ) ) {
				slotIcons[i] = wheelIcons[k].icon;
				slotIconWide[i] = wheelIcons[k].wide;
				break;
			}
		}
	}

	// named weapons first, in their point's order of preference
	for ( int rank = 0; rank < WEAPONWHEEL_VARIANTS; rank++ ) {
		for ( int i = 0; i < MAX_WEAPONS; i++ ) {
			if ( pointOfSlot[i] < 0 || rankOfSlot[i] != rank ) {
				continue;
			}
			point_t &point = points[ pointOfSlot[i] ];
			if ( point.numSlots < WEAPONWHEEL_VARIANTS ) {
				point.slots[ point.numSlots++ ] = i;
			}
		}
	}

	// then the cycling weapons no point names
	for ( int i = 0; i < MAX_WEAPONS; i++ ) {
		if ( slotDefs[i] == NULL || pointOfSlot[i] >= 0 || !owner->spawnArgs.GetBool( va( "weapon%d_cycle", i ) ) ) {
			continue;
		}
		int target = -1;
		for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
			if ( points[p].numSlots == 0 ) {
				target = p;
				break;
			}
		}
		if ( target < 0 ) {
			target = i % WEAPONWHEEL_POINTS;
		}
		if ( points[target].numSlots < WEAPONWHEEL_VARIANTS ) {
			points[target].slots[ points[target].numSlots++ ] = i;
		}
	}

	if ( g_weaponWheelDebug.GetBool() ) {
		for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
			idStr line;
			for ( int v = 0; v < points[p].numSlots; v++ ) {
				line += va( " %d:%s", points[p].slots[v], slotDefs[ points[p].slots[v] ]->GetName() );
			}
			gameLocal.Printf( "weapon wheel: point %d:%s\n", p, line.c_str() );
		}
	}
}

/*
================
idWeaponWheel::SlotOwned
================
*/
bool idWeaponWheel::SlotOwned( int slot ) const {
	return owner != NULL && slot >= 0 && slot < MAX_WEAPONS && slotDefs[slot] != NULL && ( owner->inventory.weapons & ( 1 << slot ) ) != 0;
}

/*
================
idWeaponWheel::SlotUsable

Owned, and with ammunition or allowed empty: what SelectWeapon asks.
================
*/
bool idWeaponWheel::SlotUsable( int slot ) const {
	if ( !SlotOwned( slot ) ) {
		return false;
	}
	if ( owner->spawnArgs.GetBool( va( "weapon%d_allowempty", slot ) ) ) {
		return true;
	}
#ifdef _D3XP
	if ( slot == owner->weapon_bloodstone ) {
		return true;
	}
#endif
	return SlotHasAmmo( slot );
}

/*
================
idWeaponWheel::SlotHasAmmo
================
*/
bool idWeaponWheel::SlotHasAmmo( int slot ) const {
	if ( !SlotOwned( slot ) ) {
		return false;
	}
	const char *weap = slotDefs[slot]->GetName();
#ifdef _D3XP
	return owner->inventory.HasAmmo( weap, true, owner ) != 0;
#else
	return owner->inventory.HasAmmo( weap ) != 0;
#endif
}

/*
================
idWeaponWheel::SlotRounds

Rounds of the slot's ammunition, the clip included, or -1 for a weapon that
counts none.
================
*/
int idWeaponWheel::SlotRounds( int slot ) const {
	if ( !SlotOwned( slot ) ) {
		return -1;
	}
	const char *ammoName = slotDefs[slot]->dict.GetString( "ammoType" );
	if ( !ammoName[0] ) {
		return -1;
	}
	const ammo_t type = idWeapon::GetAmmoNumForName( ammoName );
	if ( type <= 0 || type >= AMMO_NUMTYPES ) {
		return -1;
	}
	int rounds = owner->inventory.ammo[ type ];
	if ( rounds < 0 ) {
		return -1;
	}
#ifdef _D3XP
	// the expansion keeps a clip's rounds apart from the inventory
	if ( owner->inventory.clip[ slot ] > 0 ) {
		rounds += owner->inventory.clip[ slot ];
	}
#endif
	return rounds;
}

/*
================
idWeaponWheel::PickForPoint

The slot a pick of the point would select, or -1: the partner of the weapon in
hand when it is on this point, else the partner last taken from it, else the
first usable in the point's order.
================
*/
int idWeaponWheel::PickForPoint( int point ) const {
	if ( point < 0 || point >= WEAPONWHEEL_POINTS || owner == NULL ) {
		return -1;
	}
	const point_t &pt = points[point];
	if ( point == lit && steppedSlot >= 0 && SlotUsable( steppedSlot ) ) {
		return steppedSlot;
	}
	const int inHand = owner->idealWeapon;
	for ( int v = 0; v < pt.numSlots; v++ ) {
		if ( pt.slots[v] != inHand ) {
			continue;
		}
		for ( int k = 1; k <= pt.numSlots; k++ ) {
			const int candidate = pt.slots[ ( v + k ) % pt.numSlots ];
			if ( SlotUsable( candidate ) ) {
				return candidate;
			}
		}
		return -1;
	}
	if ( pt.remembered >= 0 && SlotUsable( pt.remembered ) ) {
		return pt.remembered;
	}
	for ( int v = 0; v < pt.numSlots; v++ ) {
		if ( SlotUsable( pt.slots[v] ) ) {
			return pt.slots[v];
		}
	}
	return -1;
}

/*
================
idWeaponWheel::ShownSlotForPoint

What the point shows: its pick, or an owned weapon that cannot be taken (dry),
or the first weapon this game has for it (chalk).
================
*/
int idWeaponWheel::ShownSlotForPoint( int point ) const {
	const int pick = PickForPoint( point );
	if ( pick >= 0 ) {
		return pick;
	}
	const point_t &pt = points[point];
	for ( int v = 0; v < pt.numSlots; v++ ) {
		if ( SlotOwned( pt.slots[v] ) ) {
			return pt.slots[v];
		}
	}
	return pt.numSlots > 0 ? pt.slots[0] : -1;
}

/*
================
idWeaponWheel::PointForDirection

Screen direction (y down) to point: 36 degree sectors centred on each point,
clockwise from the top.
================
*/
int idWeaponWheel::PointForDirection( float x, float y ) const {
	float degrees = RAD2DEG( idMath::ATan16( x, -y ) );
	if ( degrees < 0.0f ) {
		degrees += 360.0f;
	}
	int point = (int)idMath::Floor( ( degrees + 18.0f ) / 36.0f );
	return ( ( point % WEAPONWHEEL_POINTS ) + WEAPONWHEEL_POINTS ) % WEAPONWHEEL_POINTS;
}

/*
================
idWeaponWheel::Open
================
*/
void idWeaponWheel::Open( int nowMs ) {
	if ( shown ) {
		return;
	}
	if ( openFrac <= 0.0f ) {
		SelectStyle();
	}
	shown = true;
	shownMs = nowMs;
	loggedFocus = false;
	dotMs = 0;		// the dot starts where the aim is, without sliding there
	if ( gui != NULL ) {
		gui->Activate( true, nowMs );
		gui->HandleNamedEvent( "wheelOpen" );
	}
	PlaySound( WHEEL_SOUND_OPEN, WHEEL_CHANNEL_OPEN );
	PlaySound( WHEEL_SOUND_WHISPER, WHEEL_CHANNEL_WHISPER );
	if ( g_weaponWheelDebug.GetBool() ) {
		gameLocal.Printf( "weapon wheel: open (%s)\n", style == WHEEL_STYLE_PENTAGRAM ? "pentagram" : "HUD" );
	}
}

/*
================
idWeaponWheel::Take
================
*/
void idWeaponWheel::Take( int point ) {
	const int slot = PickForPoint( point );
	if ( slot < 0 ) {
		return;
	}
	points[point].remembered = slot;
	takePoint = point;
	takeFlash = 1.0f;
	if ( g_weaponWheelDebug.GetBool() ) {
		gameLocal.Printf( "weapon wheel: take point %d slot %d (%s)\n", point, slot, slotDefs[slot]->GetName() );
	}
	PlaySound( WHEEL_SOUND_TAKE, WHEEL_CHANNEL_TAKE );
	if ( slot != owner->idealWeapon ) {
		owner->WeaponWheelPick( slot );
	}
}

/*
================
idWeaponWheel::Finish

The button came up, attack was pressed, or something closed the wheel.
================
*/
void idWeaponWheel::Finish( bool take ) {
	if ( take && lit >= 0 ) {
		Take( lit );
	}
	if ( shown && g_weaponWheelDebug.GetBool() ) {
		gameLocal.Printf( "weapon wheel: close\n" );
	}
	shown = false;
	consumed = true;
	lit = -1;
	steppedSlot = -1;
	cvarSystem->SetCVarInteger( "ui_radialOwner", 0 );
	cvarSystem->SetCVarBool( "ui_radialCancel", false );
}

/*
================
idWeaponWheel::Cancel
================
*/
void idWeaponWheel::Cancel( void ) {
	if ( holding && !consumed ) {
		Finish( false );
	}
}

/*
================
idWeaponWheel::Step
================
*/
void idWeaponWheel::Step( int direction ) {
	if ( !holding || consumed || owner == NULL ) {
		return;
	}
	// every usable weapon in point order, pairs one at a time
	int order[ WEAPONWHEEL_POINTS * WEAPONWHEEL_VARIANTS ][ 2 ];
	int count = 0;
	int at = -1;
	const int current = lit >= 0 ? PickForPoint( lit ) : owner->idealWeapon;
	for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
		for ( int v = 0; v < points[p].numSlots; v++ ) {
			const int slot = points[p].slots[v];
			if ( !SlotUsable( slot ) ) {
				continue;
			}
			if ( slot == current ) {
				at = count;
			}
			order[count][0] = p;
			order[count][1] = slot;
			count++;
		}
	}
	if ( count == 0 ) {
		return;
	}
	at = ( at < 0 ) ? ( direction > 0 ? 0 : count - 1 ) : ( ( at + direction ) % count + count ) % count;
	if ( order[at][0] != lit ) {
		Light( order[at][0], WheelRealMs() );
	}
	lit = order[at][0];
	steppedSlot = order[at][1];
	// a cursor out on the ring turns to the choice at the same reach, or its
	// direction would light the old point again at the next motion; one in
	// the dead zone stays there
	const float reach = cursor.Length();
	if ( reach >= CursorDeadZone() ) {
		const float radians = DEG2RAD( lit * 36.0f );
		cursor.Set( idMath::Sin( radians ) * reach, -idMath::Cos( radians ) * reach );
	}
	Open( WheelRealMs() );
}

/*
================
idWeaponWheel::CursorRim

The cursor's travel: the style's outer rim, so the whole ring is in reach.
================
*/
float idWeaponWheel::CursorRim( void ) const {
	return style == WHEEL_STYLE_PENTAGRAM ? WHEEL_RIM_PENTAGRAM : WHEEL_RIM_HUD;
}

/*
================
idWeaponWheel::CursorDeadZone
================
*/
float idWeaponWheel::CursorDeadZone( void ) const {
	return CursorRim() * WHEEL_MOUSE_DEAD_ZONE;
}

/*
================
idWeaponWheel::BoundCursor

The cursor never leaves the wheel. A push past the rim holds it on the rim,
where further motion slides it round the ring; nothing of the overshoot is
kept, so reversing the mouse starts back at once.
================
*/
void idWeaponWheel::BoundCursor( void ) {
	const float length = cursor.Length();
	const float rim = CursorRim();
	if ( length > rim ) {
		cursor *= rim / length;
	}
}

/*
================
idWeaponWheel::Update
================
*/
void idWeaponWheel::Update( const usercmd_t &cmd ) {
	if ( owner == NULL || gui == NULL ) {
		return;
	}
	const int nowMs = WheelRealMs();
	const bool buttonDown = ( cmd.buttons & BUTTON_WEAPONWHEEL ) != 0;

	if ( g_weaponWheelDebug.GetBool() && owner->currentWeapon != loggedWeapon ) {
		loggedWeapon = owner->currentWeapon;
		const char *weap = loggedWeapon >= 0 ? owner->spawnArgs.GetString( va( "def_weapon%d", loggedWeapon ) ) : "";
		gameLocal.Printf( "weapon wheel: in hand slot %d (%s)\n", loggedWeapon, weap );
	}
	const bool attackDown = ( cmd.buttons & BUTTON_ATTACK ) != 0;

	if ( buttonDown && !holding ) {
		// the press
		holding = true;
		consumed = !owner->CanUseWeaponWheel();
		shown = false;
		holdStartMs = nowMs;
		lastAngles[0] = cmd.angles[PITCH];
		lastAngles[1] = cmd.angles[YAW];
		lastMouse[0] = cmd.mx;
		lastMouse[1] = cmd.my;
		cursor.Zero();
		stickMode = false;
		lit = -1;
		steppedSlot = -1;
		attackWasDown = attackDown;
		if ( !consumed ) {
			cvarSystem->SetCVarInteger( "ui_radialOwner", 1 );
			cvarSystem->SetCVarBool( "ui_radialCancel", false );
		}
	} else if ( !buttonDown && holding ) {
		// the release
		if ( !consumed ) {
			const bool tap = !shown && lit < 0 && nowMs - holdStartMs < WHEEL_TAP_MS;
			Finish( true );
			const int tapImpulse = g_weaponWheelTap.GetInteger();
			if ( tap && tapImpulse >= 0 ) {
				if ( g_weaponWheelDebug.GetBool() ) {
					gameLocal.Printf( "weapon wheel: tap, impulse %d\n", tapImpulse );
				}
				owner->PerformImpulse( tapImpulse );
			}
		}
		holding = false;
		consumed = false;
		return;
	}

	if ( !holding || consumed ) {
		return;
	}

	if ( !owner->CanUseWeaponWheel() || cvarSystem->GetCVarBool( "ui_radialCancel" ) ) {
		Finish( false );
		return;
	}

	// attack takes the lit point at once
	if ( attackDown && !attackWasDown ) {
		Finish( true );
		return;
	}
	attackWasDown = attackDown;

	// the input since the last frame: the mouse's raw counts, and the view
	// angles' change for look input that is not a mouse. The view itself is
	// held still.
	const short mouseDx = (short)( cmd.mx - lastMouse[0] );
	const short mouseDy = (short)( cmd.my - lastMouse[1] );
	lastMouse[0] = cmd.mx;
	lastMouse[1] = cmd.my;
	const short pitchDelta = (short)( cmd.angles[PITCH] - lastAngles[0] );
	const short yawDelta = (short)( cmd.angles[YAW] - lastAngles[1] );
	lastAngles[0] = cmd.angles[PITCH];
	lastAngles[1] = cmd.angles[YAW];
	const float rim = CursorRim();

	const int oldLit = lit;
	const float stickX = cvarSystem->GetCVarFloat( "ui_radialStickX" );
	const float stickY = cvarSystem->GetCVarFloat( "ui_radialStickY" );
	const bool controller = cvarSystem->GetCVarBool( "ui_radialStickActive" );
	aimLive = false;
	if ( controller && idMath::Sqrt( stickX * stickX + stickY * stickY ) >= WHEEL_STICK_THRESHOLD ) {
		// the stick points; letting go keeps the point lit
		stickMode = true;
		const int point = PointForDirection( stickX, stickY );
		if ( point != lit ) {
			lit = point;
			steppedSlot = -1;
		}
		cursor.Set( stickX, stickY );
		cursor.Normalize();
		cursor *= rim * WHEEL_REST_REACH;
		// the dot follows the stick itself, its tilt included; let go, it
		// settles on the lit point (the cursor above)
		aim.Set( stickX, stickY );
		if ( aim.Length() > 1.0f ) {
			aim.Normalize();
		}
		aim *= rim;
		aimLive = true;
	} else if ( mouseDx != 0 || mouseDy != 0 || !controller || !stickMode ) {
		// The mouse moves a cursor by its raw counts, as the menus' cursor
		// moves: the view's sensitivity, inverted pitch, smoothing and
		// acceleration do not change it, and the view angles' share of the
		// same motion is left alone (smoothing would deliver it again a frame
		// later). A controller whose stick direction is not published moves
		// it by the view angles' change at the controller's cursor speed.
		bool moved = false;
		if ( mouseDx != 0 || mouseDy != 0 ) {
			const float speed = g_weaponWheelMouseSpeed.GetFloat();
			cursor.x += mouseDx * speed;
			cursor.y += mouseDy * speed;
			moved = true;
		} else if ( controller && ( pitchDelta != 0 || yawDelta != 0 ) ) {
			const float speed = cvarSystem->GetCVarFloat( "in_weaponWheelSensitivity" );
			// turning right lowers yaw; the wheel's x grows to the right
			cursor.x -= SHORT2ANGLE( yawDelta ) * speed;
			cursor.y += SHORT2ANGLE( pitchDelta ) * speed;
			moved = true;
		}
		if ( moved ) {
			stickMode = false;
			BoundCursor();
			if ( cursor.Length() >= CursorDeadZone() ) {
				const int point = PointForDirection( cursor.x, cursor.y );
				if ( point != lit ) {
					lit = point;
					steppedSlot = -1;
				}
			} else {
				lit = -1;
				steppedSlot = -1;
			}
		}
	}

	if ( !shown && ( nowMs - holdStartMs >= WHEEL_SHOW_DELAY_MS || lit >= 0 ) ) {
		Open( nowMs );
	}
	if ( lit != oldLit && lit >= 0 ) {
		Light( lit, nowMs );
		if ( g_weaponWheelDebug.GetBool() ) {
			const int slot = ShownSlotForPoint( lit );
			gameLocal.Printf( "weapon wheel: lit point %d (%s)\n", lit, slot >= 0 ? slotDefs[slot]->GetName() : "empty" );
		}
	}
}

/*
================
idWeaponWheel::ApplyTimeScale
================
*/
void idWeaponWheel::ApplyTimeScale( float scale ) {
	timeScale = scale;
	common->SetGameTimeScale( scale );
}

/*
================
idWeaponWheel::RequestViewEffects

Before the world renders. The scene behind the wheel goes out of focus: a thin
lens focused just past the muzzle, with the view weapon kept sharp, lighter in
multiplayer, where the world goes on. Without the renderer's depth of field
(r_depthOfField 0, or a back end without it) the wheel softens the view itself
(SoftFocusAmount, DrawSoftFocus). Single player also slows the world.
================
*/
void idWeaponWheel::RequestViewEffects( void ) {
	if ( owner == NULL || gui == NULL ) {
		return;
	}
	const int nowMs = WheelRealMs();

	softFocus = 0.0f;
	if ( openFrac > 0.0f ) {
		renderViewDepthOfField_t dof;
		dof.amount = openFrac * ( gameLocal.isMultiplayer ? 0.6f : 1.0f );
		dof.flags = VIEW_DOF_SHARP_VIEW_WEAPON;
		dof.focusDistance = 12.0f;
		dof.fStop = 1.4f;
		dof.focusRange = 0.0f;
		dof.maxBlur = 18.0f;
		const bool lens = renderSystem->SetViewDepthOfField( dof );
		if ( !lens ) {
			softFocus = dof.amount;
		}
		if ( !loggedFocus && g_weaponWheelDebug.GetBool() ) {
			loggedFocus = true;
			gameLocal.Printf( "weapon wheel: %s\n", lens ? "depth of field" : "soft focus (no depth of field)" );
		}
	}

	if ( gameLocal.isMultiplayer ) {
		if ( timeScale != 1.0f ) {
			ApplyTimeScale( 1.0f );
		}
		return;
	}

	// the world slows to g_weaponWheelSlowMo over 120 ms and comes back as fast
	const float slow = g_weaponWheelSlowMo.GetFloat();
	const float target = shown ? slow : 1.0f;
	if ( timeScale != target ) {
		const int elapsed = idMath::ClampInt( 0, 100, nowMs - lastDrawMs );
		const float step = ( 1.0f - slow ) * (float)elapsed / (float)WHEEL_SLOWMO_MS;
		float next = timeScale < target ? Min( target, timeScale + Max( step, 0.001f ) ) : Max( target, timeScale - Max( step, 0.001f ) );
		if ( slow >= 1.0f ) {
			next = 1.0f;
		}
		ApplyTimeScale( next );
		if ( next == target && g_weaponWheelDebug.GetBool() ) {
			gameLocal.Printf( "weapon wheel: world speed %.2f\n", next );
		}
	}
}

/*
================
idWeaponWheel::DrawSoftFocus

The view softened without the renderer's depth of field: idPlayerView renders
the scene small (WEAPONWHEEL_SOFT_WIDTH x HEIGHT) into _scratch, as Doom 3's
double vision does, and this stretches it over the scene before the HUD
draws, as nine taps a texel apart in equal shares, so the magnified copy
reads as a blur rather than as blocks. Tap k's alpha e / (1 - (8 - k) e),
with e a ninth of the amount, leaves the scene exactly 1 - amount of itself.
================
*/
void idWeaponWheel::DrawSoftFocus( void ) {
	if ( softFocus <= 0.0f || scratchMaterial == NULL ) {
		return;
	}
	const float amount = Min( 0.95f, softFocus * 0.95f );
	const int taps = 9;
	const float share = amount / taps;
	const float du = 1.0f / WEAPONWHEEL_SOFT_WIDTH;
	const float dv = 1.0f / WEAPONWHEEL_SOFT_HEIGHT;
	for ( int k = 0; k < taps; k++ ) {
		const float u = ( k % 3 - 1 ) * du;
		const float v = ( k / 3 - 1 ) * dv;
		const float alpha = share / ( 1.0f - ( taps - 1 - k ) * share );
		renderSystem->SetColor4( 1.0f, 1.0f, 1.0f, alpha );
		renderSystem->DrawStretchPic( 0.0f, 0.0f, SCREEN_WIDTH, SCREEN_HEIGHT, u, 1.0f + v, 1.0f + u, v, scratchMaterial );
	}
	renderSystem->SetColor4( 1.0f, 1.0f, 1.0f, 1.0f );
}

/*
================
idWeaponWheel::SetColor
================
*/
void idWeaponWheel::SetColor( const char *key, float r, float g, float b, float a ) {
	const idStr base = key;
	PublishFloat( ( base + "_r" ).c_str(), r );
	PublishFloat( ( base + "_g" ).c_str(), g );
	PublishFloat( ( base + "_b" ).c_str(), b );
	PublishFloat( ( base + "_a" ).c_str(), a );
}

/*
================
idWeaponWheel::PublishFloat

Writes a value only when it moved by more than the GUI could show. Most of the
wheel's three hundred values hold still from frame to frame, and every write
costs a dictionary update, and in the retained interface a forward to the
document and a re-evaluation of what binds it.
================
*/
void idWeaponWheel::PublishFloat( const char *key, float value ) {
	float *last = NULL;
	idHashTable<float> &cache = publishedFloats[ style ];
	if ( cache.Get( key, &last ) && idMath::Fabs( *last - value ) < 0.002f ) {
		return;
	}
	cache.Set( key, value );
	gui->SetStateFloat( key, value );
}

/*
================
idWeaponWheel::PublishString
================
*/
void idWeaponWheel::PublishString( const char *key, const char *value ) {
	idStr *last = NULL;
	idHashTable<idStr> &cache = publishedStrings[ style ];
	if ( cache.Get( key, &last ) && !last->Cmp( value ) ) {
		return;
	}
	idStr copy = value;
	cache.Set( key, copy );
	gui->SetStateString( key, value );
}

/*
================
idWeaponWheel::Draw
================
*/
void idWeaponWheel::Draw( void ) {
	if ( owner == NULL || gui == NULL ) {
		return;
	}
	const int nowMs = WheelRealMs();
	const int elapsed = lastDrawMs ? idMath::ClampInt( 0, 100, nowMs - lastDrawMs ) : 0;
	lastDrawMs = nowMs;

	// open and close
	if ( shown ) {
		openFrac = Min( 1.0f, openFrac + (float)elapsed / (float)WHEEL_OPEN_MS );
	} else {
		openFrac = Max( 0.0f, openFrac - (float)elapsed / (float)WHEEL_CLOSE_MS );
	}
	takeFlash = Max( 0.0f, takeFlash - (float)elapsed / 300.0f );

	// flash in, slow out: a lit point flares in 60 ms and cools over 250 ms
	for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
		if ( p == lit && shown ) {
			heat[p] = Min( 1.0f, heat[p] + (float)elapsed / 60.0f );
		} else {
			heat[p] = Max( 0.0f, heat[p] - (float)elapsed / 250.0f );
		}
	}

	if ( openFrac <= 0.0f ) {
		return;
	}
	UpdateGui( nowMs );
	gui->Redraw( nowMs );
}

/*
================
idWeaponWheel::UpdateGui

Every animated value of the style's GUI, from the real clock. Both GUIs read
the same keys; each uses the ones it draws.
================
*/
void idWeaponWheel::UpdateGui( int nowMs ) {
	const wheelStyle_t &st = wheelStyles[ style ];
	const bool hell = style == WHEEL_STYLE_PENTAGRAM;
	const bool reduced = WheelReducedMotion();
	const float open = openFrac * openFrac * ( 3.0f - 2.0f * openFrac );
	const float since = (float)( nowMs - shownMs );
	const bool sp = !gameLocal.isMultiplayer;
	const float flicker = reduced ? 0.9f : WheelFlicker( nowMs, 0.0f );
	// the HUD's furniture breathes on a slow flicker, within a few per cent
	const float breathe = reduced ? 0.97f : 0.94f + 0.06f * ( WheelFlicker( nowMs, 7.0f ) - 0.64f ) / 0.36f;

	PublishFloat( "open", open );

	// ui_weaponWheelOffset (the engine's, openQ4's 27 by default) moves the wheel
	// sideways by a share of the view's width, in canvas units: the canvas widens
	// beyond 640 on a wide screen with ui_aspectCorrection. It stays on screen.
	{
		float canvasWidth = 640.0f;
		const int screenWidth = renderSystem->GetScreenWidth();
		const int screenHeight = renderSystem->GetScreenHeight();
		if ( cvarSystem->GetCVarBool( "ui_aspectCorrection" ) && screenWidth > 0 && screenHeight > 0 ) {
			canvasWidth = Max( 640.0f, 480.0f * (float)screenWidth / (float)screenHeight );
		}
		const float share = idMath::ClampFloat( -40.0f, 40.0f, cvarSystem->GetCVarFloat( "ui_weaponWheelOffset" ) ) * 0.01f;
		const float limit = Max( 0.0f, canvasWidth * 0.5f - ( hell ? 195.0f : 158.0f ) );
		wheelOffset = idMath::ClampFloat( -limit, limit, share * canvasWidth );
		PublishFloat( "wheel_x", wheelOffset );
	}
	PublishFloat( "veil", open * st.veil[ sp ? 0 : 1 ] );
	if ( hell ) {
		PublishFloat( "backing", open * 0.42f );
		PublishFloat( "faces", open * ( sp ? 0.07f : 0.04f ) );
		PublishFloat( "sigil", open * 0.16f * flicker );
		PublishFloat( "sigil_rot", reduced ? 0.0f : idMath::AngleNormalize360( nowMs * 0.006f ) );
		PublishFloat( "shade", open * 0.35f );
		// the circle burns round in ten pieces, then the star is traced point to
		// point from the bottom, each stroke with a spark at its burning end
		for ( int k = 0; k < WEAPONWHEEL_ARCS; k++ ) {
			const float burn = reduced ? 1.0f : WheelClamp01( ( since - k * 10.0f ) / 70.0f );
			PublishFloat( va( "arc%d", k ), open * burn * 0.7f * flicker );
		}
		SetColor( "line", st.owned.x, st.owned.y, st.owned.z, 1.0f );
		for ( int k = 0; k < WEAPONWHEEL_LINES; k++ ) {
			const float burn = reduced ? 1.0f : WheelClamp01( ( since - 70.0f - k * 40.0f ) / 90.0f );
			PublishFloat( va( "l%d", k ), burn );
			PublishFloat( va( "l%d_a", k ), open * ( burn > 0.0f ? 0.75f : 0.0f ) * ( reduced ? 1.0f : WheelFlicker( nowMs, 1.0f + k ) ) );
			PublishFloat( va( "l%d_spark", k ), ( burn > 0.0f && burn < 1.0f ) ? open : 0.0f );
		}
	} else {
		PublishFloat( "scan", open * 0.08f * breathe );
		PublishFloat( "plate_a", open * 0.42f );
		PublishFloat( "plate_e", open * 0.5f * breathe );
	}
	const float lightUp = reduced ? 1.0f : WheelClamp01( ( since - 40.0f ) / 160.0f );

	// the points
	const int inHand = owner->idealWeapon;
	const idLangDict *language = common->GetLanguageDict();
	for ( int p = 0; p < WEAPONWHEEL_POINTS; p++ ) {
		// va() keeps a small ring of buffers, so the keys are built as idStr
		const idStr key = va( "p%d", p );
		const int slot = ShownSlotForPoint( p );
		const bool owned = SlotOwned( slot );
		const bool usable = PickForPoint( p ) >= 0;
		const bool current = owned && slot == inHand;
		bool holdsInHand = false;
		for ( int v = 0; v < points[p].numSlots; v++ ) {
			holdsInHand |= points[p].slots[v] == inHand;
		}
		const float h = heat[p];
		const float ember = reduced ? 0.9f : WheelFlicker( nowMs, 3.7f * p );
		const float flash = ( p == takePoint ) ? takeFlash : 0.0f;
		// HUD: each cell is born a white flash that settles to its tint, 22 ms
		// after the one before; a newly lit cell flashes and settles in 250 ms
		const float born = ( hell || reduced ) ? 1.0f : WheelClamp01( ( since - 20.0f - p * 22.0f ) / 40.0f );
		const float settle = ( hell || reduced || born <= 0.0f ) ? 0.0f : WheelClamp01( 1.0f - ( since - 60.0f - p * 22.0f ) / 260.0f );
		const float litFlash = ( p == lit && shown && !reduced ) ? WheelClamp01( 1.0f - (float)( nowMs - litStartMs[p] ) / 250.0f ) : 0.0f;
		const float white = Max( Max( settle, litFlash ), flash );
		const float a = hell ? open * lightUp : open * born;

		if ( hell ) {
			// node: chalk, embers, or the hot flare of the lit point
			idVec3 nodeColor = owned ? ( usable ? st.owned : st.dry ) : st.chalk;
			nodeColor.Lerp( nodeColor, st.hot, Max( h, flash ) );
			const float nodeAlpha = points[p].numSlots == 0 ? 0.2f : ( owned ? 0.5f + 0.5f * h : 0.15f + 0.3f * h );
			SetColor( ( key + "_n" ).c_str(), nodeColor.x, nodeColor.y, nodeColor.z, a * Min( 1.0f, nodeAlpha * ( owned ? ember : 1.0f ) + flash ) );
			PublishFloat( ( key + "_brand" ).c_str(), holdsInHand ? a * ( 0.55f + 0.3f * ember ) : 0.0f );
			// the lit point burns: an ember glow behind its icon, dull red where it cannot be taken
			PublishFloat( ( key + "_glow" ).c_str(), a * Min( 1.0f, ( usable ? 0.8f : 0.35f ) * h * ember + 0.7f * flash ) );
		} else {
			// cell: a faint plate and hairline; owned cells firmer, the lit one bright
			idVec3 fill = hudPlate;
			float fillAlpha = owned ? 0.34f : 0.14f;
			idVec3 edge = owned ? ( usable ? hudFrame : hudWarn ) : hudFrame;
			float edgeAlpha = owned ? 0.45f * breathe : 0.16f;
			if ( owned ) {
				fill.Lerp( fill, hudBox, h * ( usable ? 1.0f : 0.4f ) );
				fillAlpha += 0.1f * h;
				edge.Lerp( edge, usable ? hudFrameHot : hudWarn, h );
				edgeAlpha += 0.5f * h;
			} else {
				edgeAlpha += 0.2f * h;
			}
			fill.Lerp( fill, hudFlash, white * 0.6f );
			edge.Lerp( edge, hudFlash, white );
			SetColor( ( key + "_f" ).c_str(), fill.x, fill.y, fill.z, a * Min( 1.0f, Max( fillAlpha, white * 0.4f ) ) );
			SetColor( ( key + "_e" ).c_str(), edge.x, edge.y, edge.z, a * Min( 1.0f, Max( edgeAlpha, white * 0.85f ) ) );
			// the HUD's pip: owned at 40%, in hand at 90%
			PublishFloat( ( key + "_pip" ).c_str(), owned ? a * ( holdsInHand ? 0.9f : 0.4f ) : 0.0f );
		}

		// what the retained documents compose their cells from: the point's
		// alpha, heat and flash, its kind (0 no weapon, 1 not found, 2 ready,
		// 3 dry) and whether it holds the weapon in hand
		PublishFloat( ( key + "_a" ).c_str(), a );
		PublishFloat( ( key + "_h" ).c_str(), h );
		PublishFloat( ( key + "_w" ).c_str(), white );
		PublishFloat( ( key + "_k" ).c_str(), slot < 0 ? 0.0f : ( !owned ? 1.0f : ( usable ? 2.0f : 3.0f ) ) );
		PublishFloat( ( key + "_in" ).c_str(), holdsInHand ? 1.0f : 0.0f );

		// icon (or the weapon's name where no retail icon is installed)
		idStr icon = slot >= 0 ? slotIcons[slot] : idStr();
		idStr label;
		if ( slot >= 0 && !icon.Length() ) {
			label = slotDefs[slot]->dict.GetString( "inv_name", slotDefs[slot]->GetName() );
			label = language->GetString( label );
		}
		PublishString( ( key + "_icon" ).c_str(), icon.c_str() );
		// the retained route turns a key ending in "icon" into a bare name; images go by path
		PublishString( ( key + "_image" ).c_str(), icon.c_str() );
		PublishFloat( ( key + "_wide" ).c_str(), ( slot >= 0 && slotIconWide[slot] ) ? 1.0f : 0.0f );
		PublishString( ( key + "_label" ).c_str(), label.c_str() );
		idVec3 iconColor;
		float iconAlpha;
		if ( slot < 0 ) {
			iconColor = st.chalk;
			iconAlpha = 0.0f;
		} else if ( !owned ) {
			iconColor = st.chalk;
			iconAlpha = ( hell ? 0.08f : 0.12f ) + 0.12f * h;
		} else if ( !usable ) {
			iconColor = st.dry;
			iconAlpha = 0.45f + 0.2f * h;
		} else {
			iconColor = st.owned;
			if ( current ) {
				iconColor.Lerp( iconColor, st.hot, 0.4f );
			}
			iconColor.Lerp( iconColor, st.hot, h );
			iconAlpha = ( 0.5f + 0.5f * h ) * ( hell ? ( h > 0.0f ? ember : 1.0f ) : breathe );
		}
		SetColor( ( key + "_i" ).c_str(), iconColor.x, iconColor.y, iconColor.z, a * Min( 1.0f, iconAlpha + white * 0.3f ) );

		// the partner of a pair, small
		int partner = -1;
		for ( int v = 0; v < points[p].numSlots && partner < 0; v++ ) {
			const int other = points[p].slots[v];
			if ( other != slot && SlotOwned( other ) ) {
				partner = other;
			}
		}
		PublishString( ( key + "_alt" ).c_str(), partner >= 0 ? slotIcons[partner].c_str() : "" );
		PublishFloat( ( key + "_altwide" ).c_str(), ( partner >= 0 && slotIconWide[partner] ) ? 1.0f : 0.0f );
		PublishFloat( ( key + "_alt_a" ).c_str(), ( partner >= 0 && slotIcons[partner].Length() ) ? a * ( 0.3f + 0.25f * h ) : 0.0f );

		// ammunition
		const int rounds = SlotRounds( slot );
		PublishString( ( key + "_ammo" ).c_str(), ( owned && rounds >= 0 ) ? va( "%d", rounds ) : "" );
		idVec3 textColor = usable ? st.digit : st.dry;
		textColor.Lerp( textColor, st.hot, h );
		SetColor( ( key + "_t" ).c_str(), textColor.x, textColor.y, textColor.z, a * ( 0.4f + 0.6f * h ) );

		// the soul cube's spiked halo turns when it is charged, as on the HUD
		const bool charged = owned && SlotHasAmmo( slot ) && !idStr::Icmp( slotDefs[slot]->GetName(), "weapon_soulcube" );
		PublishFloat( ( key + "_halo" ).c_str(), charged ? a * 0.6f : 0.0f );
	}

	// the centre names the lit point
	const int litSlot = lit >= 0 ? ShownSlotForPoint( lit ) : -1;
	idStr name, ammoLine, note;
	if ( litSlot >= 0 ) {
		name = language->GetString( slotDefs[litSlot]->dict.GetString( "inv_name", slotDefs[litSlot]->GetName() ) );
		name.ToUpper();
		const int rounds = SlotRounds( litSlot );
		if ( !SlotOwned( litSlot ) ) {
			note = language->GetString( "#str_233522" );
		} else if ( PickForPoint( lit ) < 0 ) {
			note = language->GetString( "#str_233521" );
		} else if ( litSlot == inHand ) {
			note = language->GetString( "#str_233520" );
		}
		if ( SlotOwned( litSlot ) && rounds >= 0 ) {
			ammoLine = va( "%d", rounds );
		}
	}
	PublishString( "title", name.c_str() );	// "name" is reserved in retained documents
	PublishString( "ammo", ammoLine.c_str() );
	PublishString( "note", note.c_str() );
	const float centerHeat = lit >= 0 ? heat[lit] : 0.0f;
	idVec3 nameColor;
	nameColor.Lerp( st.name, st.nameHot, centerHeat );
	SetColor( "name", nameColor.x, nameColor.y, nameColor.z, open * lightUp * ( 0.4f + 0.6f * centerHeat ) );
	idVec3 digitColor;
	digitColor.Lerp( st.digit, st.hot, centerHeat * 0.5f );
	SetColor( "digit", digitColor.x, digitColor.y, digitColor.z, open * lightUp * ( 0.4f + 0.6f * centerHeat ) );

	// the cursor dot, for the mouse and the stick alike: where the aim is,
	// eased over a few frames. It is dimmer in the dead zone, where letting go
	// takes nothing, and gathers in while it lights a point: its ring tightens
	// and brightens with the point's heat. HUD: a hard teal dot in a hairline
	// ring; pentagram: an ember in a burnt ring.
	idVec2 target = aimLive ? aim : cursor;
	if ( !aimLive && stickMode && lit >= 0 ) {
		// the stick let go: the dot settles on the lit point itself
		const float radians = DEG2RAD( lit * 36.0f );
		target.Set( idMath::Sin( radians ) * CursorRim() * WHEEL_REST_REACH, -idMath::Cos( radians ) * CursorRim() * WHEEL_REST_REACH );
	}
	const int dotDt = nowMs - dotMs;
	if ( dotMs == 0 || dotDt <= 0 || dotDt > 250 || reduced ) {
		dot = target;
	} else {
		dot += ( target - dot ) * ( 1.0f - idMath::Exp( -dotDt / 35.0f ) );
	}
	dotMs = nowMs;
	const bool showCursor = holding && !consumed;
	const float aimed = WheelClamp01( ( dot.Length() - CursorDeadZone() * 0.5f ) / ( CursorDeadZone() * 0.5f ) );
	const float locked = lit >= 0 ? heat[lit] : 0.0f;
	const float dotAlpha = showCursor ? open * ( 0.45f + 0.55f * aimed ) * ( hell ? flicker : breathe ) : 0.0f;
	idVec3 ringColor;
	ringColor.Lerp( st.owned, st.hot, locked );
	PublishFloat( "cx", WHEEL_CENTER_X + dot.x );
	PublishFloat( "cy", WHEEL_CENTER_Y + dot.y );
	PublishFloat( "cur_r", ( hell ? 10.0f : 8.0f ) * ( 1.0f - 0.22f * locked ) );
	SetColor( "cur_c", st.hot.x, st.hot.y, st.hot.z, dotAlpha );
	SetColor( "cur_e", ringColor.x, ringColor.y, ringColor.z, dotAlpha * ( 0.4f + 0.6f * locked ) );
	SetColor( "cur_g", st.owned.x, st.owned.y, st.owned.z, dotAlpha * ( hell ? 0.55f + 0.45f * locked : 0.25f + 0.35f * locked ) );
}
